# Phân biệt nhu cầu thực tế với yêu cầu thêm một công cụ

## 1. Vì sao một yêu cầu công cụ chưa chắc là một nhu cầu?

Khi phát triển **Internal Developer Platform (IDP)**, đội platform thường nhận những đề xuất nghe rất cụ thể:

- “Chúng ta cần thêm một developer portal.”
- “Hãy dùng một công cụ service catalog mới.”
- “Mỗi đội cần được tạo namespace trên Kubernetes bằng một nút bấm.”
- “Tích hợp hệ thống CI/CD khác để deploy nhanh hơn.”
- “Cần chatbot AI trả lời mọi câu hỏi vận hành.”

Những đề xuất này có thể hữu ích, nhưng chúng là **ý tưởng giải pháp**, chưa phải bằng chứng rằng tổ chức đang thiếu một công cụ. Đằng sau câu “cần portal” có thể là vấn đề không biết ai sở hữu dịch vụ; “cần Kubernetes self-service” có thể thực chất là chờ cấp môi trường; “cần chatbot” có thể phản ánh tài liệu khó tìm và không có quy trình hỗ trợ rõ ràng.

Một IDP được thiết kế như **sản phẩm nội bộ** cần giúp lập trình viên **tạo dịch vụ, cấp tài nguyên và triển khai qua lộ trình chuẩn**, có service catalog, template, self-service API, chính sách bảo vệ và cơ chế vận hành rõ ràng. Nếu đội platform vội triển khai công cụ theo đề xuất đầu tiên, tổ chức có thể có thêm giao diện và chi phí tích hợp nhưng thời gian để developer hoàn thành công việc vẫn không đổi.

**Nguyên tắc:** ghi nhận yêu cầu công cụ như một *tín hiệu cần khám phá*. Chỉ quyết định công cụ sau khi hiểu **ai đang cố làm gì, trong hoàn cảnh nào, bị cản ở đâu và kết quả nào phải tốt lên**.

Sau bài học này, người học có thể phân biệt vấn đề, nhu cầu, năng lực và giải pháp; phỏng vấn để truy ra nhu cầu thực; so sánh phương án không cần công cụ mới với phương án xây/mua; và đề xuất phép thử có tiêu chí thành công, an toàn, vận hành.

## 2. Năm lớp từ nhu cầu đến lựa chọn công cụ

Đừng đặt một tên sản phẩm ở vị trí của một vấn đề. Khi phân tích, tách yêu cầu thành năm lớp:

| Lớp | Câu hỏi | Ví dụ trong IDP |
| --- | --- | --- |
| **Bối cảnh và công việc (job)** | Khi nào người dùng cần đạt tiến bộ gì? | Khi tạo API mới, developer cần có dịch vụ chạy được trên staging |
| **Trở ngại (pain/constraint)** | Điều gì ngăn họ hoàn thành công việc? | Phải hỏi ba nhóm về template, quyền và pipeline |
| **Kết quả mong đợi (outcome)** | Thành công sẽ khác hiện tại thế nào? | Tự hoàn tất được mà ít phải chờ và vẫn đạt chuẩn an toàn |
| **Năng lực cần thiết (capability)** | Tổ chức cần cung cấp khả năng nào? | Khởi tạo chuẩn, cấp quyền theo policy, triển khai và quan sát có liên kết |
| **Phương tiện thực hiện (solution/tool)** | Dùng quy trình, API, CLI, portal, nền tảng hay sản phẩm nào? | Sửa tài liệu và quyền; hoặc bổ sung template, workflow API, portal |

Một **nhu cầu** là khoảng cách có ý nghĩa giữa kết quả người dùng cần và điều họ có thể làm trong điều kiện hiện tại. Một **năng lực** là khả năng tổ chức phải cung cấp để khép khoảng cách ấy. Một **công cụ** là phương tiện hiện thực năng lực; cùng một năng lực có thể có nhiều công cụ hoặc không cần công cụ mới.

Cần phân biệt thêm:

- **Triệu chứng:** hiện tượng người dùng quan sát được, ví dụ “mất hai ngày để có database”.
- **Nguyên nhân gốc cần xác minh:** ví dụ “ticket thường bị trả lại vì thiếu owner” hoặc “phải chờ duyệt cả trường hợp nằm trong quota”.
- **Giải pháp được đề xuất:** ví dụ “mua công cụ provisioning database”.
- **Ràng buộc bắt buộc:** ví dụ “không cấp quyền ngoài chính sách”, “mọi tài nguyên phải có owner và dấu vết thay đổi”.

Một triệu chứng có thể do nhiều nguyên nhân. Một công cụ có thể giải quyết một số nguyên nhân nhưng không giải quyết phần còn lại. Đó là lý do đội platform phải làm *discovery* trước khi chốt kiến trúc.

### 2.1. Ví dụ chuyển yêu cầu công cụ thành bài toán sản phẩm

**Phát biểu ban đầu:** “Chúng ta phải triển khai developer portal mới.”

Hỏi theo các lớp:

1. **Người dùng nào?** Developer mới, người trực vận hành, tech lead hay người cần kiểm toán?
2. **Công việc gì?** Tìm service owner, tạo dịch vụ mới hay truy cập pipeline và dashboard?
3. **Điều gì đang xảy ra?** Không tìm thấy tài liệu, metadata sai, quyền không đủ hay liên kết rời rạc?
4. **Kết quả cần cải thiện?** Thời gian tìm owner, thời gian deploy đầu tiên, tỷ lệ hoàn tất không cần trợ giúp?
5. **Khả năng nào còn thiếu?** Dữ liệu sở hữu chuẩn hóa, search, tích hợp tài khoản, workflow cấp quyền hay điểm vào thống nhất?

Nếu nguyên nhân là **owner của service không được cập nhật**, portal mới dùng cùng dữ liệu cũ vẫn trả lời sai. Nhu cầu đầu tiên là hợp đồng dữ liệu ownership và quy trình cập nhật; portal có thể trở thành kênh truy cập sau đó.

## 3. Vì sao người dùng thường yêu cầu thêm công cụ?

Người dùng đề xuất công nghệ vì họ biết điểm đau và đã hình dung cách giải quyết từ kinh nghiệm của mình. Điều đó hợp lý và đáng lắng nghe. Đội platform cần tôn trọng đề xuất, đồng thời xác minh các giả định ẩn phía sau.

| Nguồn phát sinh đề xuất | Dấu hiệu thường thấy | Điều cần làm rõ |
| --- | --- | --- |
| **Đã dùng thành công ở nơi khác** | “Công ty trước tôi dùng X rất ổn” | Điều kiện sử dụng, quy mô và trách nhiệm vận hành có giống nhau không? |
| **Đang bị cản ở một bước** | “Phải có nút bấm để hết gửi ticket” | Ticket phục vụ chính sách bắt buộc hay bù cho thiếu API? |
| **Không nhìn thấy hệ thống hiện có** | “Không có chỗ tìm log và dashboard” | Khả năng đã tồn tại nhưng khó khám phá, thiếu quyền hay liên kết? |
| **Nhiều đội dùng cách riêng** | “Mỗi đội cần CI/CD tool thống nhất” | Vấn đề là chuẩn pipeline, cấu hình, trải nghiệm lỗi hay engine? |
| **Mong muốn đổi mới công nghệ** | “Chuyển lên Kubernetes sẽ tốt hơn” | Workload cần đặc tính nào và đội có đủ năng lực vận hành không? |
| **Áp lực quản trị/mua sắm** | “Nên có sản phẩm enterprise cho đủ chức năng” | SLA, kiểm toán, quyền, hỗ trợ hoặc độ tin cậy cụ thể cần gì? |
| **Tâm lý tránh phụ thuộc** | “Tôi muốn tự làm, không phải chờ platform” | Ranh giới quyền nào tự động hóa được, ngoại lệ nào phải kiểm soát? |

Không mặc định mọi đề xuất công cụ đều sai. Công cụ mới có thể là phương án tốt nhất khi có **khoảng trống năng lực thực**, giải pháp đang dùng không đáp ứng được và lợi ích vượt chi phí áp dụng. Quyết định nên dựa trên bằng chứng về công việc, không dựa trên sở thích thương hiệu.

## 4. Phỏng vấn để đi từ lời yêu cầu đến công việc thật

### 4.1. Bắt đầu bằng sự kiện gần đây

Khi một developer nói “cần công cụ deploy mới”, các câu hỏi hữu ích là:

1. **Lần gần nhất** bạn gặp vấn đề deploy này là khi nào? Dịch vụ và môi trường thuộc loại nào?
2. Khi bắt đầu, bạn muốn kết quả gì? Khi nào bạn xem việc đó là hoàn thành?
3. Bạn đã làm từng bước ở đâu? Công cụ, tài liệu và người hỗ trợ nào tham gia?
4. Bạn bị chặn ở bước nào và trong bao lâu? Do lỗi kỹ thuật, quyền, thiếu thông tin hay chờ đội khác?
5. Bạn đã thử cách nào? Có workaround, script cá nhân hoặc nhắn riêng cho ai không?
6. Nếu không mua công cụ mới, điều gì tối thiểu phải thay đổi để làm việc được?
7. Nếu dùng công cụ mới, bước nào biến mất? Bước nào vẫn cần? Trách nhiệm vận hành sẽ thay đổi ra sao?
8. Có ticket, pipeline run hoặc dấu vết của trường hợp đó không, trong phạm vi được phép xem?

Những câu hỏi này khuyến khích người dùng kể **sự kiện thực** thay vì đoán một tính năng trong tương lai. Câu “tôi muốn một dashboard đẹp” trở thành thông tin có thể quan sát: “Tôi mất 20 phút tìm lần deploy gần nhất và chủ sở hữu dịch vụ khi có cảnh báo”.

### 4.2. Hội thoại khám phá minh họa

> **Developer:** Tôi muốn một portal mới để mọi thứ ở cùng một nơi.
>
> **Platform:** Lần gần nhất bạn mất thời gian tìm thông tin là công việc gì?
>
> **Developer:** Hôm qua có cảnh báo. Tôi không biết service này thuộc đội nào.
>
> **Platform:** Bạn tìm bằng cách nào và cuối cùng biết owner ở đâu?
>
> **Developer:** Tôi tìm trong README rồi hỏi chat. README ghi đội cũ; người trực mới biết owner hiện tại.
>
> **Platform:** Nếu một trang mới hiển thị lại cùng thông tin trong README, có giải quyết được không?
>
> **Developer:** Không. Tôi cần owner hiện tại, runbook và link dashboard đáng tin.

**Kết quả khám phá:** nhu cầu chính là thông tin ownership và vận hành chính xác, dễ tìm, có trách nhiệm cập nhật. Một cổng tập trung có thể hỗ trợ, nhưng chỉ sau khi tổ chức giải được chất lượng dữ liệu, đồng bộ danh tính và quyền truy cập.

### 4.3. Tránh câu hỏi dẫn dắt và thiên lệch mẫu

Không hỏi “nếu có portal mới bạn sẽ hài lòng hơn, đúng không?” rồi xem cái gật đầu là bằng chứng. Nên hỏi “hôm nay bạn tìm thông tin bằng cách nào?”, “bước nào không hoạt động?” và “kết quả tốt là gì?”. Khi người dùng khẳng định một công nghệ bắt buộc, ghi nhận **lý do và điều kiện kỹ thuật có thể kiểm tra**, không tranh luận bằng sở thích.

Một công cụ có thể giúp một nhóm nhưng đẩy chi phí sang nhóm khác. Với đề xuất “tự tạo database trong 30 giây”, cần phỏng vấn developer, platform engineer, security, SRE/người vận hành dữ liệu và tech lead/service owner. Họ có nhu cầu khác nhau về tốc độ, quota, backup, quyền, audit, chi phí và trách nhiệm khi sự cố.

Người trực tiếp dùng nền tảng và người chịu chi phí vận hành đều có tiếng nói. Tìm cách loại bỏ phê duyệt không cần thiết nhưng vẫn bảo đảm những kiểm soát bắt buộc, thay vì thêm thủ tục cho tất cả trường hợp.

## 5. Kiểm chứng bằng bằng chứng, không chỉ bằng phỏng vấn

Trải nghiệm kể lại có thể thiếu chính xác về thời gian và nguyên nhân. Cần đối chiếu nhiều nguồn:

| Nguồn | Có thể trả lời | Không nên suy ra trực tiếp |
| --- | --- | --- |
| Ticket hỗ trợ và lịch sử phê duyệt | Tần suất yêu cầu, thời điểm chuyển nhóm, thời gian chờ, lý do trả lại | Số ticket bằng toàn bộ nhu cầu chưa đáp ứng |
| Pipeline và hệ thống triển khai | Bước lỗi, lần thử lại, thời gian thực thi, môi trường | Thời gian job bằng toàn bộ thời gian developer chờ |
| API/event telemetry | Tỷ lệ thành công, lỗi đầu vào, thời gian xử lý, trạng thái self-service | API trả thành công đồng nghĩa công việc đã hoàn tất |
| Catalog và repository | Service nào có owner, metadata, runbook, template | Metadata có tồn tại đồng nghĩa với metadata chính xác |
| Quan sát thao tác | Chuyển ngữ cảnh, workaround, bước không được tài liệu hóa | Một buổi quan sát đại diện mọi đội |
| Khảo sát sau tác vụ | Mức nỗ lực, sự tự tin, lý do chưa hài lòng | Điểm hài lòng đơn lẻ chứng minh nguyên nhân |

Ví dụ: nếu nhiều ticket cấp môi trường bị trả lại vì thiếu service owner, vấn đề có thể là **hợp đồng dữ liệu đầu vào và quản trị ownership**, chưa chắc cần engine provisioning mới. Phải kiểm tra các ticket, mẫu lỗi và tần suất theo loại yêu cầu trước khi kết luận.

### 5.1. Hồ sơ nhu cầu có cấu trúc

Một hồ sơ discovery **minh họa, không phải schema chính thức của IDP**:

~~~yaml
need_id: ownership-discovery
segment: "Developer tham gia xử lý sự cố"
trigger: "Nhận cảnh báo cho service ít quen thuộc"
job: "Tìm owner, runbook và tín hiệu vận hành đáng tin"
current_behavior:
  - "Tìm README trong repository"
  - "Hỏi kênh chat của các đội"
observed_pain:
  - "Owner trên README không đồng nhất với thực tế"
desired_outcome: >
  Tìm được owner đang chịu trách nhiệm và điểm vào xử lý sự cố
  mà không phải hỏi qua nhiều đội.
evidence_to_validate:
  - "Thời gian tìm đúng owner trong các ca trực gần đây"
  - "Tỷ lệ service có owner chính xác"
candidate_capabilities:
  - "Quy trình cập nhật owner có người chịu trách nhiệm"
  - "Catalog có dữ liệu chuẩn và liên kết runbook"
solution_status: "Chưa chọn công cụ"
~~~

Việc để trạng thái giải pháp là “chưa chọn” có chủ ý: nhóm chưa biến lời yêu cầu thành kết luận.

### 5.2. Phân biệt quan sát, diễn giải và giả thuyết

| Loại thông tin | Ví dụ |
| --- | --- |
| **Quan sát** | Người dùng phải hỏi hai đội do catalog không có owner đáng tin |
| **Diễn giải cần kiểm chứng** | Quy trình cập nhật ownership chưa gắn vào vòng đời dịch vụ |
| **Giả thuyết giải pháp** | Yêu cầu owner trong template và đồng bộ catalog có thể giảm hỏi thủ công |
| **Quyết định sau thử nghiệm** | Ưu tiên tích hợp dữ liệu ownership; đánh giá portal nếu điểm truy cập hiện tại còn cản trở |

Phân tách những lớp này giúp backlog cho thấy điều gì đã được quan sát, điều gì còn là giả thuyết và bằng chứng nào dẫn đến quyết định.

## 6. Kỹ thuật đào sâu nhu cầu gốc

### 6.1. Viết lại bằng Jobs-to-be-Done

Sử dụng mẫu:

> **Khi** [tình huống cụ thể], **tôi muốn** [tiến bộ công việc], **để** [giá trị đạt được], **trong khi** [ràng buộc cần giữ].

Yêu cầu ban đầu: “Cho tôi quyền tự tạo database trên một portal.”

JTBD có thể kiểm chứng:

> Khi thêm chức năng cần lưu dữ liệu vào service thử nghiệm, tôi muốn có database kết nối được trong giới hạn được phép, để triển khai chức năng mà không chờ cấp phát thủ công, trong khi quyền, quota, owner và dấu vết thay đổi vẫn đúng chính sách.

Lúc này portal chỉ là **một phương án giao diện**. Năng lực nền tảng có thể gồm kiểm tra quyền, cấp phát tự động, quản lý secret reference, theo dõi trạng thái, quota và thu hồi. Người dùng thao tác qua API/CLI hoặc portal tùy bối cảnh.

### 6.2. Dùng “5 Whys” nhưng kiểm chứng mỗi bước

Tình huống **giả định**:

1. **Vì sao muốn thêm công cụ tạo môi trường?** Vì developer phải chờ hai ngày.
2. **Vì sao chờ?** Vì yêu cầu đi qua hàng đợi xử lý thủ công.
3. **Vì sao xử lý thủ công?** Vì đội platform phải kiểm tra quota và quyền theo bảng tính.
4. **Vì sao kiểm tra bằng bảng tính?** Vì chưa có API đáng tin về owner, môi trường và giới hạn.
5. **Vì sao chưa có API?** Có thể thiếu nguồn dữ liệu chuẩn và trách nhiệm cập nhật; cần xác minh.

Đây chỉ là **chuỗi giả thuyết**. Nếu log cho thấy phần lớn thời gian thực tế là chờ capacity hạ tầng, nguyên nhân sẽ khác; thêm form, portal hoặc API cũng không làm tài nguyên tự xuất hiện.

### 6.3. Đổi câu hỏi giải pháp thành câu hỏi kết quả

| Câu hỏi dễ dẫn đến công cụ | Câu hỏi tập trung nhu cầu |
| --- | --- |
| Có cần portal mới không? | Bạn mất công nhất khi tìm hay làm việc gì? |
| Nên dùng pipeline X hay Y? | Ở lần deploy gần nhất, bước nào thất bại hoặc cần trợ giúp? |
| Có cần chatbot không? | Thông tin nào bạn không tìm được, đã tìm ở đâu? |
| Muốn thêm template không? | Khi tạo service mới, cấu hình nào bạn phải làm lại? |
| Nên đưa mọi thứ lên Kubernetes? | Workload cần đặc tính nào nền tảng hiện tại chưa hỗ trợ? |
| Có nên bỏ phê duyệt? | Loại yêu cầu nào có thể tự động, loại nào phải có quyết định kiểm soát? |

Những câu hỏi này không nhằm ép mọi nhu cầu vào golden path có sẵn. Mục tiêu là khôi phục **bối cảnh, điều kiện và kết quả**, kể cả khi nhu cầu cuối cùng thật sự buộc phải chọn công cụ mới.

## 7. Bản đồ giải pháp: khi nào không cần thêm công cụ?

Sau khi xác minh nhu cầu, mở rộng không gian giải pháp trước khi chọn sản phẩm.

| Nhu cầu được xác nhận | Giải pháp nhẹ có thể thử | Khi nào công cụ mới có thể cần |
| --- | --- | --- |
| Không biết cách tạo service đạt chuẩn | Sửa hướng dẫn, đặt link đúng chỗ, bảo trì template hiện có | Mỗi đội vẫn tự lắp CI, policy và telemetry khác nhau |
| Khó tìm owner hoặc dashboard | Làm sạch metadata, gắn owner vào quy trình thay đổi, cải thiện search | Thiếu catalog truy vấn/tích hợp và nguồn dữ liệu có trách nhiệm |
| Chờ cấp database thử nghiệm | Làm rõ input, bỏ duyệt thừa trong policy cho phép, cải tiến queue | Nhu cầu đủ phổ biến để provisioning API có kiểm soát tạo giá trị |
| Deploy khó chẩn đoán | Chuẩn thông báo lỗi, runbook và link ngay trong pipeline | Engine hiện tại thiếu rollback, audit hoặc năng lực thiết yếu |
| Người mới hỏi câu lặp lại | Onboarding checklist, tài liệu có owner, thông báo lỗi tốt | Có nhu cầu tra cứu theo ngữ cảnh lớn cần search/assistant |
| Policy phát hiện muộn | Thêm kiểm tra sớm trong template/CI đang dùng | Cần engine policy nhất quán trên nhiều kênh và môi trường |

Giải pháp “nhẹ” không mặc nhiên tốt hơn. Nó là **phương án đối chứng** để biết công cụ mới đem lại giá trị thêm tương xứng với chi phí. Đôi khi sửa quyền hoặc chuẩn hóa API là đủ; đôi khi hệ thống cũ thật sự không đáp ứng yêu cầu vận hành hoặc kiểm toán.

### 7.1. Sơ đồ ra quyết định

~~~mermaid
flowchart TD
    A[Nhận yêu cầu thêm công cụ] --> B[Xác minh người dùng, công việc và kết quả]
    B --> C{Có bằng chứng về trở ngại thực tế?}
    C -->|Chưa| D[Quan sát, phỏng vấn và đo hành trình]
    D --> B
    C -->|Có| E[Phân tích nguyên nhân và ràng buộc]
    E --> F{Năng lực hiện có đáp ứng nếu cải tiến?}
    F -->|Có| G[Thử sửa quy trình, dữ liệu, tài liệu, quyền hoặc tích hợp]
    F -->|Không| H[Định nghĩa năng lực nền tảng còn thiếu]
    H --> I[So sánh build, buy và mở rộng hệ thống hiện có]
    G --> J[Đo kết quả đầu cuối và guardrail]
    I --> K[Thử nghiệm phương án nhỏ]
    K --> J
    J --> L{Nhu cầu được giải quyết?}
    L -->|Có| M[Chuẩn hóa và vận hành có kiểm soát]
    L -->|Chưa| E
~~~

Sơ đồ không phải quy tắc cứng “phải sửa tài liệu trước mọi công cụ”. Với yêu cầu an toàn hoặc tuân thủ cấp thiết, kiểm soát bắt buộc có thể định hình giải pháp ngay. Với nhu cầu thông thường, đo và thử nghiệm giúp tránh tăng công cụ khi vấn đề thuộc quy trình hay dữ liệu.

## 8. Những tình huống điển hình trong Internal Developer Platform

### 8.1. “Chúng ta cần Backstage hoặc một portal tương tự”

**Yêu cầu giải pháp:** chọn một sản phẩm developer portal/service catalog.

**Các nhu cầu có thể khác nhau:**

1. Người mới muốn tìm hướng dẫn tạo service và đầu mối liên lạc với owner.
2. Người vận hành muốn liên kết service, dashboard, on-call và runbook.
3. Tech lead muốn thấy dịch vụ nào thiếu chuẩn, policy hoặc metadata.
4. Platform engineer muốn cung cấp điểm vào cho các workflow tự phục vụ.

**Điều tra trước quyết định:**

- Catalog hiện tại có những service nào, bao nhiêu bản ghi có owner chính xác?
- Ai tạo và duy trì metadata? Khi đội đổi owner, dữ liệu cập nhật ở đâu?
- Người dùng có thể tìm thông tin qua công cụ đang có không? Họ phải chuyển bao nhiêu ngữ cảnh?
- Có yêu cầu cụ thể về quyền xem catalog, audit, API, plugin hay mở rộng tích hợp không?
- Những nhóm không dùng portal hiện tại đang giải quyết công việc bằng cách nào?

**Giả thuyết kiểm chứng:** chuẩn hóa metadata và liên kết vận hành có thể giảm thời gian tìm owner ngay cả trước khi có portal mới. Nếu người dùng vẫn phải ghép nhiều nguồn dữ liệu và thiếu điểm truy cập phù hợp, portal với hợp đồng ownership rõ ràng có thể giải quyết phần còn lại.

**Chỉ số:** thời gian tìm đúng owner, tỷ lệ metadata đáng tin, tỷ lệ tìm được runbook, số lần cần hỏi hỗ trợ. Lượt xem portal và số plugin là chỉ số sử dụng hoặc triển khai, không tự chứng minh công việc được hoàn thành.

### 8.2. “Cần công cụ mới để khởi tạo dịch vụ”

**Triệu chứng:** tạo microservice mới phải copy repository cũ, chỉnh pipeline bằng tay và hỏi cách bật telemetry.

**Nhu cầu:** khi bắt đầu một workload được tổ chức hỗ trợ, developer cần có dịch vụ deploy được, có owner, kiểm tra và khả năng quan sát mặc định.

**Các giả thuyết giải pháp:**

- Củng cố template và pipeline hiện có; bổ sung version, bảo trì và kiểm thử template.
- Tạo **software template** chuẩn, kết hợp catalog registration và validation.
- Cung cấp workflow khởi tạo qua API/CLI và portal nếu nhóm mục tiêu cần cách khám phá.
- Bổ sung đường ngoại lệ có owner cho workload nằm ngoài mẫu.

**Phép thử:** mời người mới và người có kinh nghiệm tạo cùng loại service trong môi trường thử nghiệm; ghi số bước thủ công, lần cần trợ giúp, thời gian đến deploy được xác minh, tỷ lệ thiếu policy/owner và lỗi phải sửa lại. Nếu chỉ rút ngắn thời gian tạo repository mà deploy vẫn khó, nhu cầu chưa được giải quyết.

### 8.3. “Phải có công cụ cấp hạ tầng self-service”

**Triệu chứng:** ticket cấp database, queue hoặc namespace chờ lâu.

**Nhu cầu:** một yêu cầu đủ điều kiện được xử lý rõ trạng thái, nhanh, an toàn và có quyền truy cập dùng được.

Phải xác minh độ trễ đến từ đâu:

| Trở ngại thực tế | Năng lực có thể cần | Vì sao công cụ mới chưa chắc đủ |
| --- | --- | --- |
| Thiếu thông tin hoặc owner | Validation đầu vào, metadata service chính xác | Form mới dùng dữ liệu sai vẫn bị trả lại |
| Chờ quyết định lặp lại cho trường hợp tiêu chuẩn | Policy as code, quota và tự động xét quyền | Phải xác định rõ điều kiện được tự động |
| Chờ capacity hạ tầng | Quản lý năng lực và lập lịch | Portal/API không tự tạo ra tài nguyên vật lý |
| Provision xong nhưng không kết nối được | IAM/secret integration, kiểm tra kết nối end-to-end | Báo “provisioned” không đồng nghĩa “usable” |
| Không biết ai xử lý hoặc yêu cầu đang ở đâu | Workflow status, owner, audit và thông báo | Thay engine không tự sửa hợp đồng bàn giao |

Một API tự phục vụ có thể là năng lực cần thiết. Nhưng bản thiết kế phải mô tả cách người dùng biết **yêu cầu đã được chấp nhận, đang chờ, cần phê duyệt, bị từ chối hay thực sự dùng được**.

Ví dụ hợp đồng HTTP **minh họa**, không phải API có sẵn của tổ chức:

~~~http
POST /platform/v1/resources/databases
Content-Type: application/json

{
  "service_id": "orders-api",
  "environment": "staging",
  "profile": "small-standard",
  "idempotency_key": "request-orders-staging-01"
}

HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "request_id": "req-1042",
  "status": "accepted",
  "status_url": "/platform/v1/requests/req-1042"
}
~~~

Trả **202 Accepted** chưa có nghĩa tài nguyên dùng được. Năng lực nền tảng cần xử lý idempotency, quyền, quota, audit, kiểm thử kết nối, lỗi giữa chừng, thu hồi tài nguyên và trạng thái kết thúc đúng nghĩa. Người dùng có thể gọi cùng API từ portal, CLI hoặc automation.

### 8.4. “Cần thay hệ thống CI/CD để không còn lỗi deploy”

**Yêu cầu:** thay công cụ pipeline.

| Quan sát | Hướng điều tra | Có nhất thiết phải đổi công cụ? |
| --- | --- | --- |
| Developer không biết viết pipeline | Thiếu template, tài liệu và kiểm tra đầu vào | Chưa chắc |
| Pipeline khác nhau giữa các đội | Thiếu lộ trình chuẩn và owner cho shared pipeline | Chưa chắc |
| Quyền deploy phải xin lại mỗi lần | Hợp đồng quyền, policy và danh tính workload | Chưa chắc |
| Job đợi runner hàng giờ | Capacity, concurrency, phân bổ hàng đợi | Có thể hoặc không |
| Không có rollback hay truy vết phù hợp | Yêu cầu vận hành và năng lực engine hiện có | Có thể, sau đánh giá |
| Không đáp ứng quy định kiểm toán bắt buộc | Kiểm soát và bằng chứng cưỡng chế chính sách | Phải đáp ứng yêu cầu; chọn công cụ dựa trên khả năng |

Đo thời gian từ thay đổi được chấp nhận đến **triển khai thành công có xác minh**, tỷ lệ lỗi và thời gian phục hồi, thay vì chỉ đo thời gian job trên công cụ mới.

### 8.5. “Cần chatbot AI trả lời mọi câu hỏi platform”

Nếu nhiều người hỏi lặp lại “làm sao thêm secret?”, nhu cầu có thể là **trợ giúp theo ngữ cảnh, tài liệu dễ tìm và lỗi dễ hiểu**. Có thể thử sửa thông báo lỗi, đặt hướng dẫn tại nơi thao tác, có owner và phiên bản tài liệu, công bố đường liên hệ hỗ trợ rõ ràng.

Một assistant tìm kiếm có thể có giá trị khi tri thức lớn, câu hỏi đa dạng, người dùng không biết từ khóa và cần câu trả lời theo bối cảnh. Nhưng phải kiểm tra **độ đúng, trích dẫn nguồn, độ mới, phân quyền và nguy cơ lộ dữ liệu**. Không để mô hình ngôn ngữ tự cấp tài nguyên production hoặc vượt qua policy chỉ vì người dùng viết yêu cầu bằng ngôn ngữ tự nhiên.

Các ví dụ cho thấy câu hỏi hữu ích không phải “nên mua tool nào?”, mà là “kết quả nào đang chưa đạt, và điều gì gây ra khoảng cách đó?”.

## 9. Phân biệt người dùng, người tài trợ và người vận hành

IDP là sản phẩm nội bộ, nhưng quyết định về công cụ tác động nhiều vai trò:

| Vai trò | Điều họ cần | Câu hỏi kiểm chứng |
| --- | --- | --- |
| **Developer trực tiếp sử dụng** | Tự hoàn thành công việc với ít chuyển ngữ cảnh | Có giải quyết kết quả cuối hay chỉ thêm trang mới? |
| **Tech lead / service owner** | Nhất quán kỹ thuật, dễ bảo trì, quản trị chi phí | Có giảm biến thể trái chuẩn và vẫn hỗ trợ ngoại lệ hợp lệ? |
| **Platform team** | Năng lực dùng lại, ít hỗ trợ thủ công, vận hành được | Có hợp đồng API, owner, telemetry và kế hoạch nâng cấp không? |
| **SRE** | Dịch vụ dễ quan sát, an toàn, dễ phục hồi | Ai trực? Xử lý lỗi, backup, rollback và thu hồi ra sao? |
| **Security / compliance** | Quyền tối thiểu, policy và bằng chứng đáng tin | Kiểm tra bắt buộc áp dụng tại đâu và truy vết thế nào? |
| **Quản lý kỹ thuật / tài chính** | Giá trị tương xứng tổng chi phí sở hữu | Giấy phép, tích hợp, đào tạo, vận hành đổi lấy kết quả gì? |

Ví dụ, một portal mới có thể được developer thích vì đẹp và nhiều plugin nhưng platform team phải bảo trì tích hợp với hàng chục hệ thống. Sự đánh đổi phải đo bằng **giá trị end-to-end và tổng chi phí sở hữu**, không chỉ cảm giác tích cực của một nhóm.

Điều đó không có nghĩa người phê duyệt ngân sách được tự giả định nhu cầu của developer. Cần trình bày rõ **ai được lợi ở công việc nào**, **gánh nặng chuyển sang ai** và **ràng buộc nào phải được đáp ứng**.

## 10. Quyết định sửa, mở rộng, xây hay mua

Sau khi nhu cầu được xác minh, nên so sánh những phương án đáp ứng **cùng một kết quả mong muốn**.

### 10.1. Các lựa chọn chính

1. **Cải tiến quy trình và tri thức:** giảm chuyển giao không cần thiết, sửa hướng dẫn, làm rõ trách nhiệm, làm sạch metadata, điều chỉnh quyền theo policy.
2. **Tận dụng công cụ hiện có:** dùng API, plugin, template, workflow, cấu hình và telemetry sẵn có; giảm số hệ thống phải học.
3. **Xây năng lực IDP riêng:** service catalog integration, self-service workflow, policy enforcement hoặc orchestration có hợp đồng rõ ràng.
4. **Mua/áp dụng công cụ mới:** khi nhu cầu và yêu cầu kỹ thuật đã được chứng minh, phương án đang dùng không đủ và chi phí/rủi ro chấp nhận được.
5. **Giữ lộ trình ngoại lệ được kiểm soát:** khi nhu cầu hiếm hoặc đặc thù, tự động hóa chưa có giá trị tương xứng; vẫn phải có owner, trạng thái và kiểm toán.

Không buộc chọn đúng một lựa chọn. Một IDP có thể kết hợp template hiện có, API mới và portal đang dùng. Điểm quan trọng là công cụ mới không được **che một quy trình chưa rõ trách nhiệm hoặc nguồn dữ liệu không đáng tin**.

### 10.2. Ma trận đánh giá phương án

| Tiêu chí | Cách kiểm tra |
| --- | --- |
| **Mức giải quyết JTBD** | Người dùng có hoàn thành công việc từ đầu đến cuối không? |
| **Độ phủ, tần suất** | Bao nhiêu đội và tác vụ hưởng lợi; lặp lại hay ngoại lệ hiếm? |
| **Chi phí vòng đời** | Giấy phép, hạ tầng, tích hợp, hỗ trợ, đào tạo, bảo trì và chuyển đổi |
| **Khả năng tích hợp** | Identity, catalog, CI/CD, IaC, secrets, observability, API và event |
| **An toàn và tuân thủ** | Quyền tối thiểu, audit, quota, policy, dữ liệu nhạy cảm, thu hồi |
| **Độ tin cậy vận hành** | Backup, nâng cấp, rollback, sự cố, on-call, SLO và phụ thuộc |
| **Trải nghiệm tự phục vụ** | Người mới tự khám phá; người có kinh nghiệm tự động hóa được |
| **Khả năng đảo ngược** | Có thể xuất dữ liệu, thay thế hoặc tắt phương án khi cần? |
| **Khả năng thử nghiệm** | Có thể thử trên phạm vi nhỏ và lấy bằng chứng trước khi mở rộng? |

Điểm số tổng hợp chỉ hỗ trợ thảo luận; **không thay thế điều kiện bắt buộc**. Phương án rẻ nhưng vi phạm yêu cầu bảo vệ dữ liệu hoặc không có người chịu trách nhiệm vận hành cần bị loại hoặc chỉnh sửa trước khi so sánh tiếp.

### 10.3. Ma trận quyết định minh họa

Tình huống giả định: nhiều đội muốn rút ngắn thời gian cấp môi trường staging; dữ liệu cho thấy hàng đợi phê duyệt yêu cầu tiêu chuẩn là điểm chờ lớn.

| Phương án | Tác động tới nhu cầu | Điều kiện/rủi ro |
| --- | --- | --- |
| Sửa form và tài liệu | Giảm yêu cầu thiếu thông tin, tác động vừa phải đến thời gian duyệt | Có người bảo trì hướng dẫn và schema |
| Dùng workflow hiện tại với rule tự động | Có thể loại bỏ duyệt thủ công của trường hợp đủ điều kiện | Policy, identity, quota và audit phải chính xác |
| Xây self-service API có kiểm soát | Portal, CLI, automation dùng một hợp đồng | Cần owner, retry, rollback, cảnh báo và đo kết quả |
| Mua provisioning tool mới | Có thể bổ sung engine và giao diện nếu đáp ứng tích hợp | Chi phí sở hữu, vận hành và lợi ích thực phải chứng minh |

Một lộ trình phù hợp có thể là thí điểm xét quyền tự động cho cohort tiêu chuẩn trước, đồng thời làm rõ khả năng cần API mới. Đây là **ví dụ cách so sánh**, không phải quy tắc luôn ưu tiên build hay luôn tránh buy.

## 11. Từ nhu cầu sang giả thuyết sản phẩm và thử nghiệm nhỏ

Mối liên hệ cần hiển thị từ công việc đến cơ hội, giải pháp và kiểm chứng:

~~~mermaid
flowchart TD
    A[Kết quả developer cần đạt] --> B[Cơ hội: trở ngại có bằng chứng]
    B --> C1[Cải tiến quy trình và tài liệu]
    B --> C2[Chuẩn hóa dữ liệu và hợp đồng]
    B --> C3[Thêm năng lực IDP]
    C1 --> D1[Thử nghiệm 1]
    C2 --> D2[Thử nghiệm 2]
    C3 --> D3[Thử nghiệm 3]
    D1 --> E[Đo kết quả đầu cuối và guardrail]
    D2 --> E
    D3 --> E
    E --> F[Tiếp tục, sửa hoặc bỏ phương án]
~~~

Mỗi giải pháp là một **giả thuyết**, không phải lời hứa chắc chắn. Một thử nghiệm tốt tách:

- **Giả thuyết vấn đề:** “Developer tạo service staging bị chậm chủ yếu do chưa có quy trình cấp quyền tiêu chuẩn.”
- **Giả thuyết giải pháp:** “Rule tự động xét quyền cho trường hợp staging quota thấp sẽ giảm lead time.”
- **Tiêu chí thành công:** “Cải thiện P50/P90 thời gian từ yêu cầu đến quyền deploy dùng được và giảm yêu cầu hỗ trợ trên cùng cohort.”
- **Guardrail:** “Không tăng cấp sai quyền, vượt quota, thiếu audit hoặc ticket mở lại.”
- **Điều kiện xem xét lại:** “Nếu thời gian chờ không giảm hoặc lỗi tăng, điều tra nguyên nhân thay vì mở rộng giải pháp theo mặc định.”

### 11.1. Chọn phép thử nhỏ nhưng có ý nghĩa

| Mức thử nghiệm | Ví dụ | Bằng chứng có thể thu |
| --- | --- | --- |
| Quan sát và walkthrough | Cho developer chỉ lại hành trình gần nhất | Nơi khó tìm, chuyển ngữ cảnh, hiểu sai quy trình |
| Sửa tài liệu/thông báo lỗi | Gắn hướng dẫn vào lỗi provisioning phổ biến | Tỷ lệ tự khắc phục, ticket trên mỗi tác vụ |
| Prototype chưa cấp tài nguyên thật | Minh họa workflow và trạng thái self-service | Người dùng hiểu điều kiện hoàn tất và bước tiếp theo? |
| Script/CLI giới hạn | Tự động hóa loại cấp phát staging cụ thể | Completion, rollback, quyền/cảnh báo đạt chuẩn |
| API/plugin thực nghiệm có guardrail | Kết nối catalog, policy và provisioning | Tính khả thi kỹ thuật, trạng thái, vận hành đầu cuối |
| Pilot với một số đội | Vận hành golden path cho workload chuẩn | Chất lượng trải nghiệm và tải hỗ trợ thực tế |

Không dùng một prototype giao diện để khẳng định đã giảm lead time production. Prototype xác minh **khả năng hiểu và sử dụng**; hiệu quả vận hành phải được kiểm chứng trong điều kiện tương ứng.

## 12. Đo giá trị thay vì đo số công cụ được thêm

Một platform team có thể phát hành ba template, năm plugin và một portal nhưng developer vẫn mất nhiều giờ để cấp tài nguyên. Cần đo **điều người dùng thực sự trải qua**.

| Nhu cầu | Outcome chính | Chẩn đoán và guardrail |
| --- | --- | --- |
| Tạo service mới dễ hơn | Time to first verified deploy; completion không cần trợ giúp | Số bước thủ công, thiếu owner/policy, lỗi template |
| Cấp tài nguyên nhanh, đúng | P50/P90 từ yêu cầu đến kết nối dùng được; self-service completion | Chờ duyệt, quyền sai, vượt quota, orphan resource |
| Tìm thông tin đáng tin | Thời gian tìm owner/runbook đúng; thành công tác vụ tìm kiếm | Độ chính xác metadata, hỏi hỗ trợ, quyền truy cập |
| Triển khai an toàn | Thời gian triển khai đầu cuối và tỷ lệ deploy thành công | Lỗi pipeline, rollback, policy, độ tin cậy |
| Giảm trợ giúp lặp lại | Ticket hỗ trợ trên mỗi tác vụ đủ điều kiện; công sức người dùng | Tỷ lệ bỏ dở, chuyển nhóm, làm lại |

**Task completion rate** = số công việc hoàn tất đạt điều kiện / số công việc bắt đầu hợp lệ trong cùng cohort và cửa sổ quan sát.

**Self-service completion rate** = số công việc hoàn tất mà không cần can thiệp thủ công ngoài quy trình được định nghĩa / số công việc đủ điều kiện self-service.

Phải công bố rõ **bắt đầu**, **hoàn tất**, **đủ điều kiện**, **hủy**, **ngoại lệ** và **thời gian quan sát**. API trả thành công chưa đủ để tính công việc đã xong; số lượt truy cập portal không thay thế tỷ lệ tác vụ hoàn thành.

### 12.1. So sánh trước và sau thay đổi

Ví dụ: trước khi thêm workflow cấp database, lấy baseline thời gian yêu cầu staging cùng profile và policy. Sau pilot:

1. Chọn cohort tương đương, tách yêu cầu ngoại lệ và production.
2. Đo từ lúc người dùng bắt đầu đến khi tài nguyên **dùng được và đã kiểm chứng**.
3. Báo P50/P90 lead time, tỷ lệ bỏ dở, công việc đang mở và tỷ lệ cần hỗ trợ.
4. Kiểm tra lỗi policy, tài nguyên thiếu owner, thời gian phục hồi và gánh nặng on-call.
5. Phỏng vấn những bước người dùng vẫn phải làm ngoài workflow.

Giảm thời gian xử lý của platform nhưng tăng ticket của security là **chuyển ma sát**, chưa chắc giảm chi phí tổng thể. Cần quan sát toàn hành trình.

### 12.2. Tránh bẫy “càng nhiều adoption càng tốt”

Adoption có ích khi phản ánh nhu cầu được đáp ứng, nhưng không phải mọi workload đều phải dùng chung một golden path. Ngoại lệ có thể hợp lệ. Portal được dùng nhiều vì bị bắt buộc đi qua nó có thể tăng số click mà không giảm thời gian hay lỗi. Theo dõi **mức dùng trên nhóm đủ điều kiện** cùng với outcome và lý do không dùng, thay vì lấy adoption làm mục tiêu duy nhất.

## 13. Biến quyết định thành backlog có thể truy vết

Nếu backlog chỉ ghi “cài plugin X” hoặc “thêm template Y”, người duyệt khó biết giá trị và tiêu chí hoàn tất. Mỗi hạng mục nên liên kết đến nhu cầu, bằng chứng và giả thuyết.

### 13.1. Mẫu bản ghi cơ hội sản phẩm

~~~yaml
opportunity_id: reduce-standard-resource-wait
user_segment: "Developer sở hữu service staging"
job: >
  Cấp tài nguyên tiêu chuẩn để tích hợp chức năng
  và xác minh có thể sử dụng đúng quyền.
current_problem: >
  Yêu cầu đủ điều kiện vẫn chờ xử lý thủ công
  và người dùng không thấy trạng thái.
evidence:
  - "Phân tích ticket có timestamp và lý do chờ"
  - "Quan sát thao tác trên nhiều đội"
desired_outcomes:
  - "Giảm thời gian đến kết nối thành công"
  - "Giảm hỏi hỗ trợ và nhập lại dữ liệu"
constraints:
  - "Quyền theo workload identity"
  - "Quota và policy bắt buộc"
  - "Audit và owner cho mỗi tài nguyên"
candidate_solutions:
  - "Bổ sung điều kiện tự động vào workflow hiện có"
  - "API cấp phát dùng lại cho portal và CLI"
  - "Sản phẩm provisioning tích hợp policy nếu cần"
next_test: "Pilot cho staging đủ điều kiện"
decision: "Chờ kết quả thử nghiệm"
~~~

Mẫu trên là **tài liệu phân tích sản phẩm minh họa**, không phải metadata chính thức của module. Một backlog item triển khai có thể mô tả API hay giao diện cụ thể sau khi chọn phương án, nhưng cần giữ liên kết tới opportunity để không đánh mất mục tiêu.

### 13.2. Cách ưu tiên

Đánh giá cơ hội theo **ảnh hưởng đến công việc, độ phủ và tần suất, mức cản trở, khả năng chuẩn hóa, chi phí và rủi ro**. Yêu cầu an toàn/tuân thủ bắt buộc là điều kiện cần, không bị gạt bỏ chỉ vì ít người nhắc tới.

Ví dụ, “developer mới mất nửa ngày khởi tạo service vì template hỏng” có thể quan trọng hơn đề xuất thêm plugin trang trí cho portal dù plugin dễ demo hơn. Ngược lại, một lỗi hiếm nhưng có thể gây mất dữ liệu production có thể quan trọng hơn nhiều ma sát nhỏ xuất hiện thường xuyên.

## 14. Các dấu hiệu đội platform đang tối ưu nhầm vấn đề

| Dấu hiệu | Điều có thể đang xảy ra | Cách điều chỉnh |
| --- | --- | --- |
| Roadmap là danh sách tên công cụ | Thiếu liên kết từ giải pháp đến JTBD | Gắn mỗi hạng mục với công việc, bằng chứng, outcome |
| Portal nhiều nút nhưng developer vẫn hỏi chat | Dữ liệu, quyền, tài liệu hoặc lỗi chưa đáng tin | Quan sát hành trình; xác nhận owner và dữ liệu |
| Thành công chỉ được báo bằng số plugin | Đo output thay cho giá trị | Đo completion, lead time và hỗ trợ thủ công |
| Tool mới yêu cầu login và permission riêng | Chi phí chuyển ngữ cảnh tăng | Kiểm tra SSO, tích hợp API và nỗ lực người dùng |
| Mọi đội bị ép dùng cùng một mẫu | Golden path không phù hợp mọi workload | Xác định điều kiện áp dụng và đường ngoại lệ |
| Mua tool mới nhưng giữ nguyên khâu duyệt | Nút thắt thuộc quy trình hoặc policy | Đo hàng đợi và điều kiện phê duyệt |
| API báo thành công nhưng resource chưa dùng được | Đo kỹ thuật thay cho hoàn tất công việc | Thêm xác minh đầu cuối và trạng thái rõ ràng |
| Cần một người đặc biệt để vận hành tool | Tăng phụ thuộc và rủi ro vận hành | Xác định owner, runbook, SLO, backup và hỗ trợ |
| Developer dùng script ngoài IDP | Lộ trình chuẩn có thể không phù hợp | Hỏi lý do workaround trước khi cưỡng chế |

Không nên gọi đề xuất của developer là “sai” chỉ vì họ dùng tên công cụ. Đó có thể là tín hiệu của **một trải nghiệm hiệu quả từng có** hoặc **khoảng trống mà platform team chưa quan sát được**. Khám phá lý do người dùng chọn giải pháp rồi thống nhất tiêu chí đánh giá.

## 15. Bài tập: xử lý yêu cầu “hãy làm portal mới”

**Bối cảnh giả định:** tổ chức có nhiều service, một số đội dùng wiki, một số dùng README và chat. Người dùng đề xuất đầu tư portal thay thế toàn bộ.

### Yêu cầu thực hành

1. **Chọn hai nhóm:** developer mới tạo service và SRE đang điều tra sự cố.
2. **Viết một JTBD cho mỗi nhóm:** có trigger, kết quả và điều kiện an toàn.
3. **Phỏng vấn theo sự kiện:** lấy một trường hợp tạo service và một trường hợp tìm owner/runbook gần đây; mô tả các bước thực.
4. **Lập bảng vấn đề và bằng chứng:** metadata sai, công cụ khó tìm, thiếu quyền hay không có hợp đồng giữa hệ thống?
5. **Đề xuất ba phương án:** cải tiến dữ liệu/tài liệu hiện có, bổ sung API/catalog integration, thử portal mới.
6. **Thiết kế phép thử:** chọn một cohort và loại tác vụ đủ cụ thể để đo, bao gồm người dùng thất bại hoặc bỏ dở.
7. **Đặt chỉ số:** thời gian hoàn tất, tỷ lệ thành công không cần hỗ trợ; guardrail như owner chính xác hoặc quyền truy cập.
8. **Viết quyết định có điều kiện:** bằng chứng nào cho phép mở rộng portal, và bằng chứng nào cho thấy cần ưu tiên sửa dữ liệu/quy trình?

### Bảng kết quả minh họa

| Yêu cầu nghe được | Nhu cầu sau khám phá | Giả thuyết cần thử | Chỉ số chứng minh |
| --- | --- | --- | --- |
| “Cần portal mới để xem service” | Tìm owner và liên kết vận hành khi có sự cố | Đồng bộ owner và catalog giảm hỏi hỗ trợ | Thời gian tìm owner đúng; độ chính xác metadata |
| “Cần nút tạo service” | Khởi tạo service deploy được theo chuẩn | Template tích hợp CI/policy giảm thao tác thủ công | Time to first verified deploy; first-pass success |
| “Cần công cụ xin database” | Có database staging dùng được, ít chờ | Rule xét quyền tiêu chuẩn và API trạng thái giảm lead time | P50/P90 request-to-usable; vi phạm policy |
| “Cần chatbot cho platform” | Biết cách tự sửa lỗi phổ biến | Hướng dẫn theo lỗi và tài liệu có owner giảm trợ giúp | Tỷ lệ tự khắc phục; ticket trên mỗi tác vụ |

Đây là **ví dụ minh họa**, chưa phải kết quả nghiên cứu tại một tổ chức. Bài tập hoàn thành khi mỗi phương án truy ngược được tới **nhu cầu có bằng chứng**, có tiêu chí phân biệt phương án và có điều kiện an toàn cần giữ.

### Câu hỏi tự kiểm tra

1. Vì sao “muốn service catalog mới” là tín hiệu khám phá chứ chưa phải nhu cầu đã xác minh?
2. Nếu phần lớn yêu cầu cấp tài nguyên chờ người duyệt, thêm portal có tự giảm thời gian chờ không? Cần dữ liệu gì?
3. Khi nào thay đổi tài liệu hoặc API nhỏ hợp lý hơn mua hệ thống mới, và khi nào kết luận ngược lại?
4. Vì sao phải đo từ lúc developer bắt đầu công việc đến khi **có kết quả dùng được** thay vì đo thời gian tool trả lời?
5. Làm thế nào giảm handoff nhưng vẫn duy trì quota, policy, audit và trách nhiệm vận hành?
6. Chỉ số nào cho thấy tool mới đang chuyển chi phí sang SRE hoặc security thay vì giảm ma sát tổng thể?

## 16. Kết luận ứng dụng

Với **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, service catalog, template, self-service API, golden path và chính sách bảo vệ là các **phương tiện phục vụ công việc của người dùng**. Điều đội platform cần hiểu trước mỗi yêu cầu công cụ là **tình huống sử dụng, kết quả cần đạt, nguyên nhân ma sát, điều kiện an toàn và bằng chứng hiện tại**.

Một quyết định sản phẩm tốt bắt đầu bằng nhu cầu thực tế, so sánh phương án cùng giải quyết công việc và đo kết quả đầu cuối. Khi công cụ mới thật sự cần, lý do chọn nó sẽ rõ ràng: **năng lực nào còn thiếu, ai được hưởng lợi, rủi ro nào được kiểm soát và bằng chứng nào xác nhận giá trị**. Khi không cần công cụ mới, tổ chức vẫn có thể cải thiện đáng kể bằng cách làm tốt dữ liệu, hướng dẫn, quy trình, quyền và khả năng dùng lại hệ thống hiện có.
