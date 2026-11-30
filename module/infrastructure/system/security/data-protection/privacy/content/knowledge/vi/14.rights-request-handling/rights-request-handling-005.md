# Theo dõi thời hạn và trạng thái

Một người học gửi yêu cầu xem dữ liệu cá nhân qua email vào cuối ngày thứ Sáu. Bộ phận hỗ trợ chuyển email sang nhóm kỹ thuật vào thứ Hai; nhóm kỹ thuật trả lời rằng cần xác minh tài khoản, còn nhà cung cấp lưu trữ đang kiểm tra bản sao. Hai tuần sau, ticket vẫn được gắn nhãn **“Đang xử lý”**. Không ai chắc thời hạn bắt đầu từ khi nào, ai phải thực hiện bước tiếp theo, những gì đã hoàn thành và liệu người học có được phản hồi đúng hạn hay không.

Đây là vấn đề cốt lõi của việc **theo dõi thời hạn và trạng thái yêu cầu quyền của chủ thể dữ liệu** (*data subject rights request tracking*). Một quy trình tốt phải cho biết rõ **yêu cầu đã nhận khi nào, hạn nào áp dụng, hiện đang ở bước nào, ai chịu trách nhiệm, bước nào đang bị chặn, quyết định đã được thực thi đến đâu và người yêu cầu đã được thông tin gì**.

Bài học thuộc chương **Tiếp nhận và xử lý yêu cầu** trong module **SECURITY_DATA_PROTECTION_PRIVACY**. Nội dung kết nối quản lý yêu cầu với bảo vệ quyền riêng tư trên toàn bộ vòng đời: xác định mục đích, tối thiểu hóa dữ liệu, thông báo minh bạch, quyền của chủ thể, *Privacy by Design*, chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.

> **Giới hạn pháp lý quan trọng:** Các loại quyền, thời hạn phản hồi, cách tính ngày, thời điểm bắt đầu, khả năng gia hạn, trường hợp cần xác minh hoặc làm rõ, nghĩa vụ giải thích và ngoại lệ khác nhau theo pháp luật áp dụng. Không có một con số ngày hoặc quy tắc “tạm dừng đồng hồ” chung cho mọi quốc gia. Những mốc và số ngày trong ví dụ dưới đây là **cấu hình giả định để học cách quản trị**, không phải kết luận về thời hạn pháp lý của một dịch vụ thật.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **thời hạn pháp lý** với **mục tiêu/SLA nội bộ** và các mốc phối hợp kỹ thuật.
2. Xác định những sự kiện cần lưu trong dòng thời gian: tiếp nhận, xác minh, phân loại, giao việc, quyết định, thực thi, phản hồi, hoàn tất và mở lại.
3. Thiết kế trạng thái xử lý đủ rõ để nhận biết yêu cầu đang ở đâu mà không nhầm **đóng ticket** với **đã thực hiện đầy đủ quyền**.
4. Xây mô hình dữ liệu cho hồ sơ yêu cầu, loại quyền, phạm vi, hạn, người phụ trách, bên nhận và bằng chứng.
5. Đặt cảnh báo trước hạn, cơ chế xử lý quá hạn, báo cáo tồn đọng và quy trình leo thang phù hợp.
6. Quản lý nhiều quyền trong một yêu cầu, tình huống cần xác minh, yêu cầu bổ sung và phối hợp nhà cung cấp.
7. Kiểm thử quy trình bằng kịch bản thực tế và giải thích kết quả minh bạch cho người có dữ liệu.

## 2. Theo dõi đúng hai khía cạnh: **thời hạn** và **trạng thái**

Một yêu cầu có thể ở trạng thái “đang xác minh” nhưng đã gần hết hạn phản hồi. Một yêu cầu có thể có phản hồi gửi đúng thời hạn nhưng hoạt động xóa ở một hệ thống phụ vẫn còn chưa xác minh. Vì vậy, cần quản trị **hai chiều độc lập**:

| Chiều | Câu hỏi trọng tâm | Thông tin cần có |
| --- | --- | --- |
| **Thời hạn** | Đến lúc nào phải thực hiện hành động cụ thể theo quy định và cam kết áp dụng? | Mốc nhận, quy tắc tính hạn, hạn phải phản hồi, hạn cho bước nội bộ, cảnh báo, thời điểm thực hiện. |
| **Trạng thái** | Công việc đang ở bước nào và phần nào đã hoàn thành? | Tiếp nhận, xác minh, đánh giá quyền, phân công, thực thi, chờ kết quả, phản hồi, hoàn tất. |
| **Quyết định** | Yêu cầu được đáp ứng toàn phần, một phần hay không thể đáp ứng theo điều kiện nào? | Căn cứ, phạm vi, ngoại lệ, người quyết định, bằng chứng. |
| **Thực thi** | Các hệ thống và bên nhận đã thay đổi theo quyết định chưa? | Danh sách tác vụ, kết quả API, xác nhận bên nhận, kiểm thử lại. |
| **Trao đổi** | Người yêu cầu đã được thông tin gì và khi nào? | Xác nhận, yêu cầu bổ sung hợp lệ, thông báo gia hạn khi áp dụng, phản hồi kết quả. |

**Không được dùng một giá trị `status=done` để thay cho cả năm chiều.** Việc có thể nhìn thấy một bước hoàn thành không chứng minh toàn bộ quyền đã được thực thi.

### 2.1. Phân biệt “đã phản hồi” và “đã thực thi”

- **Đã phản hồi:** tổ chức đã gửi thông tin hoặc quyết định cho người yêu cầu theo cách và thời hạn áp dụng.
- **Đã thực thi:** các thao tác cần thiết trong phạm vi quyết định đã được hoàn thành và kiểm chứng.
- **Đã đóng hồ sơ:** quy trình có bằng chứng, kết quả và những bước tiếp theo hoặc ngoại lệ đã được quản trị theo quy định.

Ba thời điểm có thể trùng nhau, nhưng không nên mặc định như vậy. Nếu gửi một email “chúng tôi đã xóa” trong khi queue hoặc nhà cung cấp vẫn giữ dữ liệu cần xóa, phản hồi đó có thể sai.

### 2.2. Một yêu cầu có thể có nhiều nhánh công việc

Một người có thể đồng thời yêu cầu truy cập dữ liệu, sửa địa chỉ liên hệ và xóa thông tin không còn cần thiết. Mỗi nhánh có thể thuộc quyền/điều kiện khác, cần đầu mối và bằng chứng riêng. Hồ sơ tổng có thể dùng chung kênh liên hệ nhưng **không được đánh dấu tất cả thành công chỉ vì một nhánh đã xong**.

## 3. Xác định thời hạn theo quy tắc áp dụng

### 3.1. Không bắt đầu bằng việc chọn số ngày trong công cụ ticket

Câu hỏi đầu tiên không phải “Chúng ta đặt SLA 7 hay 30 ngày?” mà là:

1. Yêu cầu liên quan tới **loại quyền nào** và hoạt động xử lý nào?
2. **Pháp luật nào, lãnh thổ nào, loại tổ chức và vai trò nào** áp dụng?
3. Quy định xác định **mốc bắt đầu tính hạn** như thế nào?
4. Hạn được tính theo **ngày lịch, ngày làm việc, tháng, giờ** hay một cách khác?
5. Có yêu cầu **xác nhận tiếp nhận**, phản hồi nội dung, thông báo gia hạn, giải thích từ chối hoặc mốc riêng không?
6. Có khả năng gia hạn/điều chỉnh trong điều kiện nào? Ai được quyết định và cần bằng chứng gì?
7. Yêu cầu có cần xử lý bằng một thủ tục riêng vì loại dữ liệu, quyền trẻ em hoặc tính chất tranh chấp không?

Cần có **bảng quy tắc pháp lý đã được xác định và rà soát**, sau đó mới tự động tính hạn. Không dựa vào đồng hồ mặc định của một hệ thống CRM để kết luận tuân thủ.

### 3.2. Những thời hạn khác nhau dễ bị nhầm

| Loại mốc | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Hạn pháp lý phản hồi quyền | Thời điểm phải có phản hồi/hành động theo quy định áp dụng. | Hạn phản hồi yêu cầu truy cập theo quy tắc đã xác định. |
| Hạn thông báo hoặc quyết định gia hạn | Thời điểm phải thông báo phù hợp nếu có cơ chế gia hạn. | Thông báo lý do và thời hạn bổ sung trong điều kiện được phép. |
| Mục tiêu tiếp nhận nội bộ | Thời gian nhóm hỗ trợ phải gắn mã và phân loại. | Xử lý yêu cầu mới trong ca làm việc phù hợp. |
| Hạn phối hợp kỹ thuật | Thời điểm nhóm dữ liệu/API phải hoàn tất bước được giao. | Truy xuất danh mục dữ liệu trước hạn phản hồi. |
| Hạn chờ nhà cung cấp | Thời gian mong muốn bên nhận xác nhận phạm vi thực thi. | Trả kết quả đối chiếu bản sao theo hợp đồng/quy trình. |
| Hạn kiểm tra/đóng hồ sơ | Thời điểm hoàn tất xác minh và lưu hồ sơ. | QA lại kết quả thực thi sau khi người dùng được phản hồi. |

**Hạn nội bộ thường cần sớm hơn hạn pháp lý** để có đủ thời gian xác minh, xử lý ngoại lệ, phối hợp các hệ thống và viết phản hồi. Nhưng mục tiêu nội bộ không tự thay đổi thời hạn luật định.

### 3.3. Trạng thái chờ không tự động dừng thời hạn

Các trạng thái như:

- `awaiting_identity_verification` — chờ xác minh;
- `awaiting_user_clarification` — chờ làm rõ;
- `awaiting_vendor` — chờ bên nhận;
- `awaiting_legal_review` — chờ đánh giá;
- `blocked_by_system_failure` — gặp lỗi hệ thống;

**không có nghĩa đồng hồ pháp lý được tạm dừng**. Ảnh hưởng của các tình huống đó đến cách tính hạn phải được xác định riêng theo pháp luật áp dụng.

Nếu quy định có cơ chế điều chỉnh hoặc gia hạn, hồ sơ phải ghi **căn cứ, sự kiện, thời điểm, người ra quyết định, nghĩa vụ thông báo và hạn mới**. Không sửa trực tiếp ngày hạn cũ mà không giữ lịch sử.

### 3.4. Tính chính xác ngày, giờ và múi giờ

Những điểm cần ghi rõ trong bộ quy tắc:

- Mốc tính từ **ngày tiếp nhận, thời điểm tiếp nhận, ngày đủ điều kiện** hay một sự kiện khác theo luật?
- “Một tháng” có phải được tính như **một tháng theo lịch**, không phải mặc định 30 ngày?
- Hạn rơi vào cuối tuần hoặc ngày nghỉ được xử lý thế nào theo luật áp dụng?
- Giờ chốt là 00:00, cuối ngày hay một thời điểm cụ thể theo quy định?
- Hệ thống dùng múi giờ nào để tính và hiển thị; múi giờ hiển thị có đúng với ngữ cảnh quyền không?
- Có nhiều quốc gia có quy tắc khác nhau cho cùng một người hoặc hoạt động không?

Ví dụ, hệ thống có thể lưu timestamp chuẩn trong cơ sở dữ liệu và hiển thị giờ địa phương, nhưng **việc chuyển đổi múi giờ không quyết định quy tắc pháp lý**. Nếu luật tính theo ngày ở một địa điểm cụ thể, bộ tính hạn phải phản ánh điều đó.

## 4. Mô hình quản trị thời hạn

### 4.1. Bốn mốc nên được quản lý rõ

1. **`received_at`:** thời điểm tổ chức thực sự nhận yêu cầu qua kênh được chấp nhận.
2. **`applicable_rule_ref`:** tham chiếu đến quy tắc thời hạn đã xác định theo bối cảnh.
3. **`response_due_at`:** thời hạn cụ thể được tính bằng quy tắc đó.
4. **`response_sent_at`:** thời điểm phản hồi phù hợp thực sự được gửi.

Thực tế có thể cần các mốc khác cho quyết định gia hạn, thực thi, phản hồi bổ sung hoặc xử lý khiếu nại. Nhưng bốn mốc trên giúp tránh nhầm “ticket tạo ngày nào” với “yêu cầu nhận ngày nào”.

### 4.2. Lưu ngày hạn **và cách tính**

Chỉ lưu `due_date = 2026-12-20` không đủ để biết vì sao chọn ngày đó. Cần giữ **mã quy tắc, phiên bản, input tính toán, quyết định điều chỉnh và người xác nhận**.

Ví dụ hồ sơ giả lập, không phải thời hạn pháp lý:

~~~yaml
request_id: DSR-DEMO-005
received_at: "2026-11-30T09:15:00+07:00"
rights:
  - access
deadline:
  rule_ref: INTERNAL_TRAINING_RULE_20_CALENDAR_DAYS
  rule_version: example_v1
  rule_source: hypothetical_training_policy_only
  response_due_at: "2026-12-20T09:15:00+07:00"
  time_zone: Asia/Ho_Chi_Minh
  extension_applied: false
  legal_validation_status: not_applicable_demo
owner: privacy_request_team
request_status: in_progress
response_sent_at: null
~~~

**Đây là quy tắc nội bộ giả định để minh họa phép theo dõi**, không phải phát biểu rằng pháp luật quy định 20 ngày. Trong hệ thống thật, `rule_ref` cần trỏ đến quy tắc đã được đánh giá phù hợp. Thời điểm hạn phụ thuộc cách tính của quy định; không được tự chọn một công thức chung từ ví dụ này.

### 4.3. Thời hạn tổng và hạn từng công việc

Nếu hạn phản hồi tổng là một mốc, nhóm có thể đặt các hạn nội bộ sớm hơn:

| Công việc | Chủ sở hữu | Mục tiêu nội bộ | Bằng chứng hoàn thành |
| --- | --- | --- | --- |
| Tiếp nhận và phân loại | Hỗ trợ/quyền riêng tư | Sớm sau khi nhận theo quy trình. | Đã nhận diện yêu cầu, loại quyền và kênh. |
| Xác minh phù hợp | Nhóm xác minh | Đủ sớm để không cản trở các bước sau. | Phương thức, kết quả, mức dữ liệu thu. |
| Xác định phạm vi/nguồn dữ liệu | Chủ dữ liệu | Trước hạn quyết định. | Bản đồ tài sản và bên nhận cần kiểm tra. |
| Đánh giá căn cứ/ngoại lệ | Quyền riêng tư/pháp lý | Có khoảng dự phòng trước phản hồi. | Ý kiến và phạm vi xử lý đã duyệt. |
| Thực thi theo quyết định | Kỹ thuật/nhà cung cấp | Trước mốc cần hoàn thành. | Kết quả API, job và xác nhận. |
| Kiểm chứng và phản hồi | Chủ hồ sơ | Trước hạn theo quy tắc áp dụng. | Kết quả QA và thông báo đã gửi. |

Hạn nội bộ có thể điều chỉnh theo độ phức tạp, nhưng **không được đẩy hạn pháp lý theo các bước nội bộ**.

## 5. Thiết kế trạng thái xử lý dễ hiểu và có trách nhiệm

Một workflow chi tiết giúp biết yêu cầu đang gặp vướng mắc gì. Tuy nhiên, có quá nhiều trạng thái khiến mọi người khó cập nhật và người dùng khó theo dõi.

### 5.1. Nhóm trạng thái cốt lõi

| Trạng thái đề xuất | Ý nghĩa | Điều kiện chuyển tiếp |
| --- | --- | --- |
| `received` | Đã tiếp nhận qua kênh hợp lệ của tổ chức. | Ghi mốc tiếp nhận, loại yêu cầu, người điều phối. |
| `triaging` | Đang phân loại quyền, mục đích và phạm vi. | Có kết quả phân loại hoặc lý do cần làm rõ. |
| `verification_pending` | Cần xác minh phù hợp trước một số hành động. | Xác minh thành công hoặc quyết định xử lý khi không thể xác minh. |
| `assessment_in_progress` | Đang xem xét căn cứ, ngoại lệ, phạm vi xử lý. | Có quyết định hoặc yêu cầu chuyên trách bổ sung. |
| `fulfillment_in_progress` | Các nhóm đang thực thi nội dung đã quyết định. | Các công việc có kết quả, có thể còn phần phụ thuộc. |
| `verification_of_fulfillment` | Đang kiểm chứng thay đổi đã có hiệu lực. | Xác minh với nguồn và các hệ thống liên quan. |
| `response_preparing` | Đang chuẩn bị phản hồi phù hợp. | Nội dung được rà soát, kênh gửi sẵn sàng. |
| `response_sent` | Đã gửi phản hồi hoặc thông báo theo phạm vi xác định. | Đối chiếu còn việc nào cần theo dõi không. |
| `closed` | Đã hoàn tất/ghi nhận quyết định và các bước bắt buộc theo quy trình. | Có bằng chứng, không còn nghĩa vụ chưa quản trị. |
| `reopened` | Có thông tin mới, lỗi thực thi hoặc cần xử lý lại. | Ghi lý do, mốc thời gian và deadline liên quan. |

Những trạng thái là **thiết kế tham khảo**, không phải danh sách bắt buộc của luật. Cần thêm các kết quả như **đáp ứng một phần**, **không đáp ứng theo ngoại lệ**, **yêu cầu được rút** hoặc **không đủ điều kiện** ở trường quyết định riêng; đừng dùng mỗi nhãn status để chứa tất cả thông tin.

### 5.2. Trạng thái công việc và trạng thái quyền có thể khác nhau

Ví dụ: yêu cầu đang ở `response_preparing` nhưng một tác vụ xóa ở nhà cung cấp có trạng thái `vendor_pending`. Nếu hồ sơ tổng chưa ghi nhận phần chưa xác minh, giao diện có thể báo “đã hoàn tất” không chính xác.

Mô hình thực tế nên có:

- **Trạng thái hồ sơ tổng:** bước quản trị hiện tại.
- **Trạng thái từng quyền/mục đích:** quyết định và mức hoàn thành.
- **Trạng thái tác vụ:** kỹ thuật, bên nhận hoặc thủ tục cụ thể.
- **Trạng thái giao tiếp:** thông báo đã gửi/chưa gửi, cần bổ sung gì.
- **Trạng thái thời hạn:** còn thời gian, gần hạn, quá hạn, đã phản hồi theo cách phù hợp.

### 5.3. State machine minh họa

~~~mermaid
stateDiagram-v2
    [*] --> Received
    Received --> Triaging
    Triaging --> VerificationPending: Can xac minh
    VerificationPending --> Assessment: Xac minh du dieu kien
    Triaging --> Assessment: Da du thong tin
    Assessment --> Fulfillment: Quyet dinh can thuc thi
    Assessment --> ResponsePreparing: Co quyet dinh phan hoi
    Fulfillment --> VerifyFulfillment
    VerifyFulfillment --> ResponsePreparing: Co ket qua
    VerifyFulfillment --> Fulfillment: Can khac phuc
    ResponsePreparing --> ResponseSent
    ResponseSent --> Closed: Hoan tat dieu kien dong
    Closed --> Reopened: Phat hien sai lech / thong tin moi
    Reopened --> Assessment
~~~

**Dòng chuyển trạng thái không tự thay đổi thời hạn pháp lý.** Từng sự kiện chuyển cần lưu người thực hiện, thời điểm và lý do; những chuyển ngoại lệ phải được kiểm soát.

### 5.4. Không biến “chờ” thành trạng thái cuối

`awaiting_vendor` và `awaiting_legal_review` có thể là **nhãn nguyên nhân chặn** hoặc trạng thái của tác vụ con. Chúng cần:

- Người/đơn vị đang chờ.
- Việc cụ thể cần hoàn thành.
- Mốc follow-up.
- Mức độ ảnh hưởng đến hạn tổng.
- Quy trình leo thang nếu bên phụ thuộc không phản hồi.

Nếu không có bốn thông tin này, trạng thái chờ chỉ làm ticket chìm khỏi bảng theo dõi.

## 6. Thiết lập quy tắc chuyển và điều kiện hoàn tất

### 6.1. Mỗi trạng thái có đầu vào, đầu ra và chủ sở hữu

Để tránh ticket chuyển qua lại vô nghĩa, nên mô tả:

| Chuyển trạng thái | Điều kiện đầu ra được kiểm tra | Người chịu trách nhiệm |
| --- | --- | --- |
| Received → Triaging | Đã nhận dạng kênh, thời điểm và chủ hồ sơ. | Nhóm tiếp nhận. |
| Triaging → Assessment | Đã xác định loại quyền, phạm vi sơ bộ và các yêu cầu xác minh cần thiết. | Điều phối viên DSR. |
| Assessment → Fulfillment | Có quyết định hợp lệ và những tác vụ triển khai cụ thể. | Người có thẩm quyền theo phân cấp. |
| Fulfillment → Verify | Các tác vụ đã báo kết quả hoặc ghi rõ phần còn tồn. | Chủ nhóm thực thi. |
| Verify → ResponsePreparing | Có bằng chứng phù hợp và thông tin phản hồi đúng thực tế. | QA/quyền riêng tư. |
| ResponsePreparing → ResponseSent | Nội dung và kênh gửi đã được xác nhận. | Chủ hồ sơ. |
| ResponseSent → Closed | Đã hoàn tất nghĩa vụ theo hồ sơ, phần tiếp theo có chủ sở hữu và hạn khi cần. | Chủ hồ sơ/người kiểm soát. |

Các điều kiện phải được điều chỉnh theo loại quyền. Một phản hồi từ chối hợp lệ trong trường hợp có căn cứ sẽ có quy trình khác yêu cầu xóa nhiều hệ thống, nhưng vẫn cần **quyết định và bằng chứng**.

### 6.2. Đóng hồ sơ không phải cách làm đẹp báo cáo

Không được đóng sớm để giảm số yêu cầu mở hoặc tránh chỉ số quá hạn. Nếu còn nghĩa vụ bắt buộc chưa hoàn tất, cần thể hiện ở hồ sơ hoặc tác vụ theo dõi có trách nhiệm, không để mất dấu.

Ngược lại, không bắt mọi trường hợp phải có dữ liệu được xóa mới được đóng. Một yêu cầu có thể được giải quyết bằng cung cấp dữ liệu, sửa thông tin, phản hồi về ngoại lệ hợp lệ hoặc biện pháp khác theo luật áp dụng.

## 7. Quản lý tình huống cần xác minh hoặc làm rõ

### 7.1. Xác minh danh tính tương xứng

Một yêu cầu truy cập dữ liệu có thể đòi xác minh để không tiết lộ thông tin cho người khác. Tuy nhiên, **đòi giấy tờ tùy thân trong mọi trường hợp** có thể tạo rào cản, thu thêm dữ liệu nhạy cảm và làm tăng rủi ro.

Cần xem xét:

- Người gửi có đang đăng nhập qua kênh đã được xác thực không?
- Họ yêu cầu thông tin nhạy cảm ở mức nào?
- Có thể xác minh bằng phương án ít dữ liệu hơn không?
- Có trường hợp đại diện pháp lý hoặc trẻ em cần kiểm tra thẩm quyền không?
- Dữ liệu xác minh được lưu ở đâu, bao lâu và ai được xem?

### 7.2. Xác minh ảnh hưởng hạn ra sao?

Tách hai khía cạnh:

- **Vận hành:** thời gian chờ bổ sung khiến các công việc sau bị phụ thuộc.
- **Pháp lý:** có được thay đổi mốc tính hạn hoặc gia hạn không phải được xác định từ quy định áp dụng.

Không suy ra “người dùng chưa gửi giấy tờ nên tự động dừng đồng hồ”. Nếu trường hợp cụ thể có quy tắc ảnh hưởng tới hạn, phải ghi **căn cứ, sự kiện, thời điểm và cách tính** được rà soát, đồng thời truyền đạt phù hợp.

### 7.3. Cần làm rõ một yêu cầu quá rộng

Câu “Cho tôi tất cả dữ liệu” có thể được xử lý bằng cách tra hồ sơ hoặc hỏi thêm theo điều kiện pháp luật. Việc làm rõ giúp xác định phạm vi nhưng **không tự động cho phép trì hoãn vô hạn**.

Ví dụ câu hỏi rõ ràng:

> Bạn muốn nhận dữ liệu liên quan đến tài khoản học, lịch sử hoàn thành, các bản ghi hỗ trợ hay toàn bộ dữ liệu thuộc phạm vi quyền áp dụng? Chúng tôi sẽ giải thích những phần có thể cung cấp và cách xử lý.

Không yêu cầu người dùng phải biết tên bảng database, tên nhà cung cấp hoặc thuật ngữ pháp lý để được tiếp nhận.

## 8. Nhiều loại quyền và nhiều phạm vi trong một hồ sơ

### 8.1. Không gộp mọi quyền vào cùng một hạn không có căn cứ

Ví dụ người học gửi:

> “Tôi muốn xem dữ liệu về mình, sửa tên trong chứng nhận và không còn nhận email quảng cáo.”

Có ít nhất ba phần:

| Nhánh | Câu hỏi xử lý | Nhóm hệ thống có thể tham gia |
| --- | --- | --- |
| Truy cập dữ liệu | Dữ liệu nào thuộc phạm vi cung cấp, có thông tin người thứ ba không? | Tài khoản, lịch sử học, hỗ trợ, dữ liệu phân tích. |
| Chỉnh sửa | Tên hiện tại có sai không, dữ liệu nào là nguồn đúng? | Hồ sơ, chứng nhận, bản sao được đồng bộ. |
| Không nhận marketing | Đây là rút lại lựa chọn hoặc phản đối theo căn cứ áp dụng? | Danh sách gửi, công cụ quảng cáo, nhà cung cấp. |

Mỗi nhánh có thể có **quy tắc thời hạn, bằng chứng và kết quả riêng**. Hệ thống có thể gửi phản hồi chung hoặc riêng tùy yêu cầu, miễn là phạm vi và thời hạn được quản trị chính xác.

### 8.2. Yêu cầu trùng lặp và yêu cầu bổ sung

Người dùng có thể gửi lại cùng nội dung qua email và form. Không nên tạo hai hồ sơ độc lập dẫn đến trả kết quả không nhất quán; nhưng cũng không được **xóa mốc nhận ban đầu** khi gộp yêu cầu.

Cần lưu liên kết giữa các thông điệp, nguồn tiếp nhận, mốc thực tế và lý do gộp. Nếu có nội dung mới, đánh giá xem đó là **bổ sung vào hồ sơ hiện tại** hay **một yêu cầu khác** theo quy định và tình huống cụ thể.

### 8.3. Trường hợp nhiều lãnh thổ

Nếu hệ thống phục vụ người dùng ở nhiều nơi, không nên mặc định thời hạn ngắn nhất hoặc dài nhất là quy tắc pháp lý duy nhất. Cần lưu **khung áp dụng, căn cứ xác định, quy tắc được cấu hình và trường hợp cần chuyển chuyên trách**.

Một chỉ số SLA toàn cầu có thể vẫn hữu ích để vận hành, nhưng không thay thế việc đánh giá tuân thủ riêng theo khu vực và quyền.

## 9. Bản đồ dữ liệu, bản sao và bên nhận là yếu tố quyết định tiến độ

Một yêu cầu xóa hoặc truy cập có thể liên quan đến nhiều nơi hơn hồ sơ chính.

### 9.1. Nơi dữ liệu có thể tồn tại

| Nhóm tài sản | Ví dụ | Công việc cần theo dõi |
| --- | --- | --- |
| Database chính | Tài khoản, tiến độ, kết quả học. | Xác định dữ liệu và quy tắc quyền liên quan. |
| Kho phân tích | Sự kiện sử dụng, điểm suy luận, báo cáo. | Xem nguồn liên kết, mục đích và khả năng nhận diện. |
| Hệ thống gửi tin | Email marketing và thông báo dịch vụ. | Phân biệt mục đích, cập nhật lựa chọn hoặc quyền. |
| Tệp người dùng | Ảnh, bài tập, phiếu hỗ trợ. | Kiểm tra dữ liệu người thứ ba và quyền truy cập. |
| Log/trace | Mã tài khoản, IP, thông tin thao tác. | Xem nghĩa vụ và ngoại lệ theo mục đích an ninh/vận hành. |
| Cache/queue | Bản sao tạm, tác vụ đang chờ hoặc retry. | Ngăn tái áp dụng dữ liệu hoặc trạng thái đã xử lý. |
| Backup | Bản sao lịch sử. | Quản lý thời hạn, khôi phục và ngoại lệ nếu không chỉnh sửa trực tiếp. |
| Môi trường QA/dev | Bản copy production, dữ liệu debug. | Tìm dữ liệu cá nhân thật còn tồn tại. |
| Nhà cung cấp | Hạ tầng, phân tích, hỗ trợ, công cụ AI. | Xác định vai trò, nghĩa vụ phối hợp, xác nhận kết quả. |

Không phải mọi tài sản đều luôn nằm trong phạm vi một quyền hoặc phải bị xóa tức thì. **Điều phải làm là xác định đúng phạm vi, căn cứ, nghĩa vụ và trạng thái của từng tác vụ**, tránh tuyên bố chung chung.

### 9.2. Quản lý việc chờ đối tác

Một nhà cung cấp có thể cần thời gian đối chiếu hệ thống của họ, nhưng chậm trễ đó **không mặc nhiên gia hạn thời hạn pháp lý** của tổ chức. Cần giao việc sớm, có điều khoản/hợp đồng hoặc quy trình phối hợp, theo dõi hạn nội bộ, người chịu trách nhiệm và cấp leo thang.

### 9.3. Kết quả phải có mức tin cậy

Phân biệt:

- `task_submitted` — đã gửi yêu cầu sang hệ thống.
- `task_acknowledged` — hệ thống/bên nhận xác nhận đã nhận.
- `task_processed` — bên nhận báo đã thực hiện.
- `task_verified` — đã có bằng chứng hoặc cơ chế xác minh phù hợp.
- `task_failed` — lỗi, chưa có kết quả.
- `task_exception_review` — phát sinh ngoại lệ cần đánh giá.

Một yêu cầu API nhận HTTP 202 thường chỉ thể hiện đã chấp nhận xử lý bất đồng bộ; **không nên coi đó là bằng chứng dữ liệu đã được xóa hoặc sửa**.

## 10. Bảng điều khiển và cảnh báo trước hạn

Một dashboard có ích phải giúp nhóm phát hiện **việc cần làm tiếp**, không chỉ cho thấy tổng số ticket.

### 10.1. Những nhóm theo dõi

| Nhóm | Ý nghĩa | Hành động |
| --- | --- | --- |
| **Mới nhận, chưa phân loại** | Có nguy cơ bỏ sót kênh hoặc loại quyền. | Phân công triage và xác định hạn. |
| **Đang xử lý, còn dư thời gian** | Có người phụ trách và kế hoạch. | Theo dõi các bước, tránh chờ tới phút cuối. |
| **Gần hạn** | Cần quyết định hoặc bước tiếp theo sớm. | Ưu tiên xử lý và rà soát phần còn thiếu. |
| **Quá hạn** | Đã vượt một hạn theo quy tắc đang áp dụng. | Leo thang, xử lý, ghi nguyên nhân và nghĩa vụ khắc phục. |
| **Chờ xác minh/làm rõ** | Phụ thuộc người yêu cầu hoặc bước xác minh. | Theo dõi mốc nhắc và xem ảnh hưởng pháp lý riêng. |
| **Chờ chuyên trách/nhà cung cấp** | Có phụ thuộc nội bộ hoặc bên ngoài. | Chỉ định người chịu trách nhiệm follow-up. |
| **Đã phản hồi, chưa xác minh đủ thực thi** | Nguy cơ đóng sớm hoặc thông tin phản hồi chưa chính xác. | Kiểm chứng phần còn lại và quản lý nghĩa vụ liên quan. |
| **Yêu cầu mở lại** | Có dữ liệu mới hoặc sai lệch. | Ghi lý do và đánh giá thời hạn mới/cũ phù hợp. |

### 10.2. Chỉ số nên đo

- **Số yêu cầu đang mở theo quyền, mục đích và độ phức tạp.**
- **Số yêu cầu chưa xác định được quy tắc hạn**, cần xử lý sớm.
- **Tỷ lệ phản hồi đúng hạn theo quy tắc áp dụng**, phân biệt với tỷ lệ đóng nội bộ.
- **Số quá hạn và thời gian quá hạn**, tách theo nguyên nhân.
- **Thời gian chờ xác minh, quyết định, kỹ thuật và nhà cung cấp.**
- **Tỷ lệ yêu cầu có bằng chứng thực thi đầy đủ** khi thuộc phạm vi cần thực thi.
- **Số lần phải mở lại**, tình huống tác vụ lỗi hoặc dữ liệu xuất hiện lại.
- **Khối lượng yêu cầu có dữ liệu người thứ ba**, ngoại lệ hoặc nhiều khu vực pháp lý.

Không nên chạy đua “đóng càng nhanh càng tốt” nếu điều đó khiến nhóm từ chối thiếu căn cứ, gửi dữ liệu nhầm người hoặc bỏ sót hệ thống.

### 10.3. Cảnh báo theo thời gian còn lại

Có thể thiết kế nhắc việc tại các mốc như 50%, 75%, 90% thời gian nội bộ đã sử dụng, hoặc một số ngày trước hạn đã tính. Đây là **ngưỡng vận hành minh họa**, không phải mốc luật định.

Cảnh báo cần bao gồm:

1. Mã yêu cầu và quyền liên quan.
2. Hạn theo quy tắc áp dụng và múi giờ.
3. Trạng thái, người đang chịu trách nhiệm.
4. Công việc chặn tiến độ hoặc chưa được quyết định.
5. Đường dẫn vào hồ sơ có quyền truy cập phù hợp.
6. Mức leo thang và hành động mong đợi.

Không đưa toàn bộ nội dung yêu cầu, giấy tờ xác minh hoặc dữ liệu nhạy cảm vào thông báo gửi rộng qua chat/email nội bộ.

## 11. Đối phó yêu cầu gần hạn và quá hạn

### 11.1. Gần hạn không phải lúc để tự sửa deadline

Nếu hồ sơ còn chờ nhà cung cấp hoặc quyết định pháp lý, người phụ trách cần:

- Rà soát việc thực sự còn thiếu và phạm vi có thể hoàn thành.
- Tăng ưu tiên, chuyển cấp phụ trách khi cần.
- Kiểm tra có cơ chế gia hạn hợp lệ hay thông báo bắt buộc nào áp dụng không.
- Chuẩn bị phản hồi trung thực về phạm vi và kết quả theo quy định.
- Ghi nguyên nhân, chủ sở hữu và kế hoạch xử lý tiếp theo.

**Không dùng trường `extended=true` như cách ẩn cảnh báo quá hạn** nếu chưa xác định căn cứ và thủ tục gia hạn theo pháp luật áp dụng.

### 11.2. Khi đã quá hạn

Cần:

1. Không che giấu hoặc đổi ngày nhận để làm mất dấu quá hạn.
2. Xác định quyền, hạn và những nghĩa vụ phản hồi thực tế.
3. Leo thang người có thẩm quyền, ưu tiên xử lý và ngăn thiệt hại tiếp diễn.
4. Ghi nhận lý do chậm, hệ thống hoặc bên phụ thuộc liên quan.
5. Thông tin tới người yêu cầu hoặc cơ quan liên quan khi có nghĩa vụ.
6. Hoàn tất công việc còn thiếu, kiểm chứng và phân tích ngăn tái diễn.

Một phản hồi muộn **không được ghi thành đúng hạn** chỉ vì hệ thống cho phép sửa trường `response_sent_at`.

### 11.3. Điều chỉnh hạn có kiểm soát

Nếu một quy định thực sự cho phép gia hạn hoặc thay đổi mốc, cần lưu:

~~~yaml
deadline_adjustment:
  request_id: DSR-DEMO-005
  adjustment_type: example_extension_if_legally_permitted
  legal_rule_ref: must_be_validated
  triggering_facts_ref: case_specific_evidence
  approved_by: authorized_reviewer
  decision_at: null
  original_due_at: "2026-12-20T09:15:00+07:00"
  revised_due_at: null
  notice_required: to_be_assessed
  notice_sent_at: null
  audit_event_ref: null
~~~

Đây chỉ là **cấu trúc minh họa**. Không có một cơ chế gia hạn giống nhau trên mọi hệ thống pháp luật; không được tự điền `revised_due_at` để đẩy hạn khi quy tắc áp dụng chưa cho phép.

## 12. Dữ liệu quản trị: hồ sơ tổng, nhánh quyền và tác vụ

Một thiết kế dễ vận hành cần **dữ liệu có cấu trúc**, không chỉ ghi trong ô bình luận của ticket.

### 12.1. Hồ sơ tổng

Các trường thường hữu ích:

| Trường | Ý nghĩa |
| --- | --- |
| `request_id` | Mã yêu cầu ổn định. |
| `subject_ref` | Tham chiếu người có dữ liệu, bảo vệ quyền truy cập. |
| `requester_role` | Chủ thể trực tiếp hay người đại diện đã được xác minh. |
| `received_at`, `source_channel` | Mốc nhận và kênh. |
| `applicable_rule_ref` | Quy tắc thời hạn theo khung áp dụng. |
| `response_due_at` | Thời hạn được tính và xác nhận. |
| `owner_id`, `escalation_owner` | Ai chịu trách nhiệm và ai nhận leo thang. |
| `overall_status` | Bước điều phối hiện tại. |
| `communication_state` | Đã gửi xác nhận, yêu cầu làm rõ, quyết định, phản hồi hay chưa. |
| `privacy_risk_flags` | Dữ liệu nhạy cảm, trẻ em, tác động cao, nhiều người. |
| `audit_ref` | Lịch sử thay đổi và bằng chứng trong kho phù hợp. |

### 12.2. Nhánh quyền/mục đích

~~~json
{
  "case_id": "DSR-DEMO-005",
  "rights": [
    {
      "right_type": "access",
      "scope": ["learning-account", "learning-progress"],
      "decision": "under_review",
      "fulfillment": "not_started",
      "response_due_at": "2026-12-20T09:15:00+07:00"
    },
    {
      "right_type": "rectification",
      "scope": ["certificate-display-name"],
      "decision": "approved_for_correction",
      "fulfillment": "in_progress",
      "response_due_at": "2026-12-20T09:15:00+07:00"
    }
  ],
  "common_owner": "privacy-request-team",
  "example_only": true
}
~~~

Hai nhánh cùng hạn trong ví dụ **không chứng minh chúng luôn có cùng thời hạn theo luật**. Bộ quy tắc thực tế có thể tạo những hạn khác nhau cho các quyền khác nhau.

### 12.3. Tác vụ con

~~~yaml
task_id: DSR-DEMO-005-T03
request_id: DSR-DEMO-005
right_type: rectification
system_ref: certificate-service
action: update_approved_display_name
owner: certificate-service-team
status: processing
internal_target_at: "2026-12-10T17:00:00+07:00"
result_ref: null
verified_at: null
blocking_reason: null
~~~

Không nên lưu giá trị tên mới hoặc giấy tờ chứng minh trong tệp quản trị nếu hệ thống tác vụ chỉ cần **tham chiếu tới dữ liệu được bảo vệ**.

### 12.4. Lịch sử sự kiện bất biến về mặt quản trị

Một timeline tốt giữ sự kiện đã xảy ra thay vì sửa dòng cũ để “trông đẹp”:

~~~json
[
  {
    "event_id": "evt-01",
    "request_id": "DSR-DEMO-005",
    "event_type": "received",
    "at": "2026-11-30T09:15:00+07:00",
    "actor_role": "intake",
    "evidence_ref": "secure-intake-reference"
  },
  {
    "event_id": "evt-02",
    "request_id": "DSR-DEMO-005",
    "event_type": "assigned",
    "at": "2026-11-30T10:10:00+07:00",
    "actor_role": "privacy-requests",
    "evidence_ref": "assignment-reference"
  }
]
~~~

Đây là ví dụ định dạng; “bất biến” cần được bảo đảm bằng quyền ghi, lịch sử phiên bản, kiểm soát thay đổi và bảo vệ nhật ký thích hợp. Không nên ghi dữ liệu cá nhân không cần thiết trong từng event.

## 13. Tự động hóa có kiểm soát

### 13.1. Tự động hóa điều gì?

Có thể hỗ trợ:

- Tạo mã yêu cầu và mốc nhận từ kênh tiếp nhận.
- Phân loại sơ bộ nội dung, gắn cờ trường hợp khó.
- Tính hạn từ bộ quy tắc đã được rà soát và lưu phiên bản.
- Giao tác vụ theo danh mục hệ thống.
- Nhắc trước hạn và leo thang.
- Ghi nhận trạng thái tác vụ bất đồng bộ.
- Chặn đóng khi thiếu bằng chứng bắt buộc.
- Tạo dự thảo phản hồi từ kết quả đã được phê duyệt.
- Phát hiện trạng thái cũ được khôi phục hoặc tác vụ lỗi.

Những hoạt động này giúp giảm lỗi vận hành nhưng **không nên tự kết luận căn cứ, ngoại lệ pháp lý hoặc từ chối quyền** chỉ bằng nhãn do mô hình AI gán.

### 13.2. Pseudocode kiểm tra hạn

~~~typescript
type DeadlineStatus = "unknown" | "on_track" | "due_soon" | "overdue";

function classifyDeadline(input: {
  dueAtMs: number | null;
  nowMs: number;
  alertWindowMs: number;
  responseCompleted: boolean;
}): DeadlineStatus {
  if (input.dueAtMs === null) return "unknown";

  // Hàm giả định hạn đã được tính theo quy tắc pháp lý thích hợp.
  // responseCompleted phải dựa trên bằng chứng phản hồi hợp lệ,
  // không chỉ là ticket đã chuyển sang trạng thái "closed".
  if (input.responseCompleted) return "on_track";

  if (input.nowMs > input.dueAtMs) return "overdue";
  if (input.dueAtMs - input.nowMs <= input.alertWindowMs) {
    return "due_soon";
  }
  return "on_track";
}
~~~

Mã chỉ minh họa **phân loại dựa trên một hạn đã được xác định**; nó không tính hạn pháp lý, không xử lý gia hạn hoặc lịch sử phản hồi muộn. Nếu dùng để đo tuân thủ, phải lưu thêm **thời điểm phản hồi thực tế** và so sánh với hạn áp dụng cho giai đoạn đó.

### 13.3. Kiểm soát việc đóng hồ sơ

Một quy tắc nghiệp vụ có thể yêu cầu:

~~~text
Trước khi chuyển sang CLOSED:
  - Có quyết định đã được rà soát cho từng quyền/phạm vi.
  - Có trạng thái và bằng chứng của các tác vụ bắt buộc.
  - Có nội dung và thời điểm phản hồi phù hợp.
  - Các ngoại lệ còn tồn tại có căn cứ và người phụ trách.
  - Không còn công việc bắt buộc bị bỏ quên.
  - Quyết định đóng được ghi cùng người thực hiện và thời điểm.
~~~

Không ép hệ thống phải có tất cả tác vụ ở trạng thái `deleted`, vì yêu cầu truy cập, sửa và phản đối có cách hoàn thành khác nhau. Điều kiện hoàn tất phải **phụ thuộc loại quyền và quyết định hợp lệ**.

### 13.4. Tự động nhắc không thay trách nhiệm con người

Cần có chủ hồ sơ chịu trách nhiệm xem cảnh báo, điều phối công việc và quyết định trường hợp ngoại lệ. Một hệ thống tự gửi 10 email mà không ai có trách nhiệm xử lý vẫn có thể để quá hạn.

## 14. Thiết kế bảo vệ quyền riêng tư cho chính hệ thống theo dõi

Công cụ quản lý yêu cầu quyền thường chứa thông tin nhạy cảm: lý do yêu cầu xóa, tranh chấp, giấy tờ xác minh hoặc dữ liệu của người khác. **Một quy trình bảo vệ quyền riêng tư cũng phải bảo vệ dữ liệu mà nó thu trong khi vận hành.**

### 14.1. Những điểm kiểm soát cần thiết

- Chỉ thu thông tin cần để nhận diện, xác minh và xử lý yêu cầu.
- Dùng **tham chiếu tới kho an toàn** thay vì sao chép toàn bộ hồ sơ vào ticket.
- Phân quyền theo tác vụ và vai trò; không cho mọi nhóm hỗ trợ xem dữ liệu nhạy cảm.
- Che nội dung trong thông báo cảnh báo hoặc bảng tổng hợp rộng.
- Có thời hạn/tiêu chí giữ cho hồ sơ yêu cầu, nhật ký và tài liệu xác minh.
- Bảo vệ dữ liệu gửi cho nhà cung cấp ticket, AI hỗ trợ hoặc công cụ báo cáo.
- Hạn chế xuất CSV danh sách yêu cầu với thông tin người thật.
- Kiểm tra lịch sử truy cập và xử lý sự cố theo quy trình phù hợp.

### 14.2. Không lưu tài liệu xác minh vô thời hạn

Nếu phải xem giấy tờ hoặc thông tin quan hệ gia đình để xác minh người đại diện, cân nhắc có thể lưu **kết quả/phương thức đã xác minh** và tham chiếu phù hợp thay cho bản sao tài liệu đầy đủ. Việc giữ bằng chứng phải có căn cứ, thời hạn và quyền truy cập tương xứng.

### 14.3. Không dùng AI để quyết định quyền một cách không kiểm soát

Công cụ AI có thể gợi ý loại yêu cầu hoặc tóm tắt công việc, nhưng đầu vào có thể chứa dữ liệu nhạy cảm. Cần xem mục đích, nhà cung cấp, điều kiện xử lý, tính chính xác và việc người có thẩm quyền kiểm tra kết quả. Trạng thái “mô hình nhận định không hợp lệ” **không phải căn cứ đủ để từ chối quyền**.

## 15. Phân công người chịu trách nhiệm và leo thang

| Vai trò | Công việc chính | Điều cần theo dõi |
| --- | --- | --- |
| Đầu mối tiếp nhận | Ghi nhận mốc nhận, nhận diện ý định, chuyển đúng tuyến. | Yêu cầu chưa phân loại hoặc kênh bị bỏ sót. |
| Điều phối viên yêu cầu quyền | Quản lý hồ sơ tổng, hạn, nhánh quyền và phụ thuộc. | Các yêu cầu gần hạn, thiếu quy tắc hoặc thiếu người xử lý. |
| Phụ trách quyền riêng tư/pháp lý | Xác định luật, căn cứ, ngoại lệ, gia hạn khi áp dụng. | Quyết định chưa hoàn thành, vấn đề pháp lý phát sinh. |
| Chủ hệ thống/dữ liệu | Xác định dữ liệu và nơi xử lý thực tế. | Kho chưa kiểm tra, dữ liệu người thứ ba, bản sao. |
| Kỹ sư phần mềm/dữ liệu | Thực thi quyền trong API, database, queue và dashboard. | Lỗi job, chờ xác nhận, dữ liệu tái xuất hiện. |
| Bảo mật | Hỗ trợ xác minh và bảo vệ hồ sơ xử lý. | Nguy cơ giả mạo, quyền truy cập và sự cố. |
| Quản lý nhà cung cấp | Phối hợp bên nhận và theo dõi phản hồi. | Bên nhận chậm, phạm vi chưa xác minh. |
| QA/kiểm soát chất lượng | Kiểm tra kết quả thực thi đúng phạm vi. | Tác vụ báo thành công nhưng dữ liệu chưa đổi. |
| Người có thẩm quyền leo thang | Gỡ vướng vấn đề gần hạn, quá hạn, ngoại lệ. | Quyết định và nguồn lực xử lý khẩn. |

Sơ đồ trách nhiệm phải phù hợp cơ cấu thực tế. Điều quan trọng là **một yêu cầu luôn có một người chịu trách nhiệm điều phối tổng thể**, kể cả khi hàng chục người tham gia các tác vụ con.

### 15.1. Quy tắc leo thang thực tế

Có thể thiết kế:

- Không xác định được quy tắc hạn → chuyển chuyên trách ngay, không mặc định hạn dài.
- Không có người nhận việc → cảnh báo quản lý công việc.
- Chờ đối tác vượt mốc nội bộ → leo thang bên quản lý đối tác và chủ hồ sơ.
- Còn ít thời gian mà thiếu quyết định pháp lý → ưu tiên xem xét phù hợp.
- Đã quá hạn hoặc phát hiện sai lệch phản hồi → báo người có thẩm quyền và kích hoạt khắc phục.
- Có nguy cơ tiết lộ dữ liệu sai người → phối hợp quy trình bảo mật/sự cố, không tiếp tục xuất dữ liệu chỉ để kịp hạn.

Không cần định ra thời điểm leo thang duy nhất cho mọi trường hợp; có thể dựa vào **độ nhạy cảm, độ phức tạp và phần thời gian còn lại**.

## 16. Tình huống xuyên suốt: yêu cầu truy cập và chỉnh sửa tiến độ học

### 16.1. Bối cảnh

Vào **09:15 ngày 30/11/2026 (giờ Việt Nam)**, một người học gửi yêu cầu:

> “Tôi muốn biết dữ liệu nào của tôi đang được lưu và sửa tên trên chứng nhận. Tôi cũng muốn biết hệ thống có dùng tiến độ học của tôi để đánh giá nhân viên hay không.”

Đây có thể liên quan đến:

- Truy cập dữ liệu của người học.
- Chỉnh sửa tên trên chứng nhận.
- Yêu cầu thông tin/giải thích về mục đích và bên nhận.
- Có thể cần xem xét quyền khác nếu người học nêu thêm phản đối xử lý.

### 16.2. Chọn quy tắc hạn trong ví dụ

Giả sử **chỉ để luyện quản trị**, một chính sách nội bộ giả định đặt mục tiêu phản hồi trong **20 ngày lịch tính từ mốc nhận** và hạn được hệ thống cấu hình là **09:15 ngày 20/12/2026**. Đây không phải mốc luật định; người phụ trách vẫn phải xác định thời hạn pháp lý thực tế trước khi dùng trong sản phẩm.

Đội đặt các hạn nội bộ sớm hơn:

| Mốc giả định | Công việc | Lý do |
| --- | --- | --- |
| 30/11 | Ghi nhận yêu cầu, phân loại và giao chủ hồ sơ. | Không để mất mốc nhận. |
| 02/12 | Hoàn tất xác minh phù hợp và xác định phạm vi. | Có đầu vào để xử lý dữ liệu. |
| 05/12 | Hoàn thành danh sách hệ thống và các dữ liệu cần đánh giá. | Có thời gian xử lý nhiều nguồn. |
| 10/12 | Kết quả sửa chứng nhận và kiểm tra bản sao chính. | Chừa thời gian cho QA. |
| 14/12 | Rà soát điều kiện cung cấp dữ liệu, ngoại lệ, người thứ ba. | Tránh tiết lộ sai hoặc giải thích thiếu. |
| 17/12 | Chuẩn bị và xác minh phản hồi cuối cùng. | Có khoảng dự phòng trước hạn giả định. |
| 20/12 | Mốc phản hồi nội bộ giả định. | Không dùng thay thời hạn luật định. |

Các mốc trên là lịch **minh họa**, không áp dụng bắt buộc cho mọi đơn vị hoặc tình huống.

### 16.3. Dòng thời gian thực tế

| Ngày | Sự kiện | Trạng thái/hành động |
| --- | --- | --- |
| 30/11 | Email được nhận và gán mã. | `received`; lưu mốc tiếp nhận. |
| 01/12 | Hỗ trợ phân loại truy cập + chỉnh sửa + giải thích mục đích. | `triaging`; tạo các nhánh yêu cầu. |
| 02/12 | Người dùng được xác minh qua kênh phù hợp. | Xác minh hoàn thành, không thay mốc nhận nếu luật không cho phép. |
| 04/12 | Tìm ra thông tin tiến độ còn ở kho phân tích. | Bổ sung tác vụ tìm dữ liệu/phân tích. |
| 08/12 | Dịch vụ chứng nhận sửa tên, nhưng bản PDF cũ còn ở tệp xuất. | Nhánh chỉnh sửa chưa thể tự coi hoàn tất nếu bản sao cần xử lý còn tồn. |
| 11/12 | Người phụ trách đánh giá dữ liệu cần cung cấp và dữ liệu người khác. | Nhánh truy cập đang đánh giá. |
| 15/12 | QA xác nhận phạm vi xử lý bản sao và kết quả thích hợp. | `verification_of_fulfillment`. |
| 17/12 | Phản hồi được rà soát và gửi theo kết quả thực tế. | `response_sent`; lưu bằng chứng gửi. |
| Sau đó | Đóng khi các điều kiện và việc còn lại được quản trị đầy đủ. | `closed` nếu đáp ứng quy tắc đóng. |

Với mốc giả định 20/12, phản hồi ngày 17/12 là trước hạn nội bộ đó. **Điều này chưa chứng minh đáp ứng luật**, vì phải dùng quy tắc pháp lý áp dụng và kiểm tra nội dung phản hồi thực tế.

### 16.4. Nếu đối tác phản hồi chậm?

Giả sử dữ liệu chứng nhận được lưu ở nhà cung cấp và họ chưa hoàn thành đối chiếu đến 16/12. Cần:

1. Kiểm tra phạm vi yêu cầu và nghĩa vụ với bên nhận.
2. Leo thang theo hợp đồng/quy trình đã đặt.
3. Rà soát thời hạn pháp lý và khả năng điều chỉnh hợp lệ, không tự dời deadline vì “vendor pending”.
4. Chỉ phản hồi những gì có thể chứng minh; không hứa bản sao đã xử lý khi chưa có xác nhận.
5. Có người theo dõi phần còn thiếu và kế hoạch khắc phục.

### 16.5. Nếu có sai lệch sau khi đóng?

Hai tuần sau, người học vẫn thấy tên cũ trên chứng nhận tải xuống. Cần **mở lại hoặc tạo hồ sơ khắc phục có liên kết** theo quy trình, kiểm tra cache/bản sao và xác định ảnh hưởng đến phản hồi trước đó. Không xóa lịch sử yêu cầu cũ chỉ để làm trạng thái trông nhất quán.

## 17. Tình huống bổ sung

### A. Tắt email marketing nhưng job vẫn gửi

Người dùng phản đối nhận quảng cáo. Ticket được đóng vì đã đổi `marketing_allowed=false`, nhưng queue email đã có một chiến dịch chờ chạy. Cần kiểm tra job ở thời điểm thực thi, trạng thái không liên hệ tại các bên nhận và kết quả kiểm chứng. **Trạng thái UI không đủ chứng minh đã dừng mục đích bị phản đối khi có nghĩa vụ.**

### B. Yêu cầu xóa gửi qua chat bị bỏ sót

Người dùng nói “Hãy xóa tài khoản của tôi” trong cuộc hội thoại hỗ trợ. Nhân viên chỉ trả lời hướng dẫn chung nhưng không ghi nhận vào hệ thống yêu cầu quyền. Cần có quy trình nhận diện ý định từ mọi kênh phù hợp, ghi mốc tiếp nhận và chuyển đầu mối; không bắt người dùng phải dùng đúng thuật ngữ pháp lý.

### C. Xác minh kéo dài vì đòi tài liệu không cần

Người học đã đăng nhập và gửi yêu cầu về dữ liệu của chính tài khoản nhưng bị yêu cầu nộp ảnh giấy tờ tùy thân, rồi ticket ở trạng thái “chờ người dùng” nhiều tuần. Cần rà soát mức xác minh cần thiết, nguy cơ thu thập thừa và **ảnh hưởng thời hạn theo luật thực tế**; không mặc định mọi thời gian chờ do người dùng chịu.

### D. Yêu cầu có dữ liệu người thứ ba

Người học yêu cầu bản ghi hội thoại hỗ trợ, trong đó có thông tin của giáo viên và bạn học. Đội xử lý cần đánh giá quyền truy cập, bảo vệ dữ liệu người khác, khả năng che thông tin và thời hạn phản hồi. Không gửi nguyên tệp chỉ để nhanh đóng yêu cầu.

### E. Người đại diện yêu cầu cho trẻ em

Một người tự nhận là phụ huynh yêu cầu toàn bộ lịch sử tương tác của trẻ. Cần xác minh thẩm quyền tương xứng, xem pháp luật và lợi ích của trẻ, phạm vi quyền; không tự coi quyền đại diện là không giới hạn. Trạng thái hồ sơ phải thể hiện **đang xác minh hoặc đánh giá**, không suy ra được gia hạn chỉ vì trường hợp phức tạp.

### F. Khôi phục backup làm sống lại dữ liệu cũ

Yêu cầu chỉnh sửa đã thực hiện trên database chính, sau đó hệ thống khôi phục backup khiến địa chỉ cũ quay trở lại. Cần quy trình khôi phục có kiểm tra các thay đổi theo quyền chủ thể, phát hiện sai lệch và sửa lại khi thích hợp. Đóng hồ sơ không được khiến tổ chức mất khả năng nhận ra lỗi tái xuất hiện.

## 18. Các lỗi vận hành thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Đặt một hạn cố định cho mọi quốc gia và quyền. | Có thể sai nghĩa vụ áp dụng. | Cấu hình theo luật, quyền, ngữ cảnh và phiên bản quy tắc được rà soát. |
| Tính hạn từ ngày nhân viên tạo ticket. | Mất mốc yêu cầu thực sự được nhận. | Giữ `received_at` độc lập với `created_at`. |
| Coi trạng thái “chờ xác minh” là tự dừng đồng hồ. | Có thể vô tình quá hạn. | Tách trạng thái vận hành khỏi phép tính thời hạn pháp lý. |
| Âm thầm sửa ngày hạn khi gần quá hạn. | Mất dấu lịch sử và căn cứ. | Ghi quyết định, lý do, phiên bản và hạn trước/sau theo quy định. |
| Gộp nhiều quyền vào một nhãn `in_progress`. | Không biết nhánh nào xong hoặc trễ. | Quản lý nhánh quyền và tác vụ con. |
| Đóng hồ sơ khi chỉ gửi email xác nhận. | Người dùng nghĩ yêu cầu đã được xử lý. | Phân biệt xác nhận nhận, phản hồi quyết định và thực thi. |
| Đóng sau HTTP 202 từ dịch vụ xóa. | Tác vụ có thể còn ở queue. | Theo dõi trạng thái hoàn tất và kiểm chứng phù hợp. |
| Chỉ có chủ hệ thống, không có chủ hồ sơ tổng. | Tác vụ bị đùn đẩy. | Có điều phối viên chịu trách nhiệm deadline và giao tiếp. |
| Nhà cung cấp chậm thì tự gia hạn deadline. | Có thể không có căn cứ gia hạn. | Leo thang, đánh giá quy định và ghi đúng quy trình điều chỉnh. |
| Chỉ đo tỷ lệ ticket đóng. | Khuyến khích đóng sớm và bỏ qua chất lượng. | Đo hạn, kết quả thực thi, sai lệch và mở lại. |
| Gửi dữ liệu nhạy cảm trong email nhắc việc. | Tạo thêm bản sao và người truy cập. | Chỉ gửi ID, trạng thái và liên kết an toàn. |
| Dùng AI tự từ chối yêu cầu quyền. | Quyết định có thể sai, thiếu căn cứ và khó giải thích. | Có người chịu trách nhiệm và kiểm tra chuyên môn. |
| Không xem tác vụ bị chạy lại sau khôi phục. | Dữ liệu cũ hoặc mục đích bị dừng có thể xuất hiện lại. | Kiểm soát phiên bản, replay, QA sau restore. |

## 19. Câu hỏi tự kiểm tra

**Câu 1.** Người dùng gửi yêu cầu vào thứ Sáu nhưng nhân viên chỉ tạo ticket vào thứ Hai. Có thể tự dùng thứ Hai làm mốc bắt đầu không?

**Gợi ý:** Không suy ra từ thời điểm tạo ticket. Cần lưu mốc nhận thực tế và xác định quy tắc bắt đầu hạn theo luật áp dụng.

**Câu 2.** Yêu cầu đang ở trạng thái `awaiting_vendor`. Có được tự cộng thêm 10 ngày vào hạn pháp lý?

**Gợi ý:** Không. Trạng thái chờ là sự kiện vận hành; gia hạn chỉ khi có căn cứ, điều kiện, quyết định và thông báo phù hợp theo quy định.

**Câu 3.** Vì sao một trường `status=closed` không đủ chứng minh đã hoàn tất yêu cầu?

**Gợi ý:** Có thể chưa có quyết định, bằng chứng thực thi, kiểm tra queue/bên nhận hoặc phản hồi thực chất.

**Câu 4.** Một yêu cầu gồm truy cập và chỉnh sửa. Vì sao nên theo dõi hai nhánh?

**Gợi ý:** Phạm vi dữ liệu, điều kiện, hệ thống, cách hoàn thành và thời hạn có thể khác nhau; một nhánh xong không có nghĩa nhánh kia xong.

**Câu 5.** Một email “đã xóa dữ liệu” được gửi, nhưng dịch vụ xóa mới phản hồi HTTP 202. Điều gì cần làm?

**Gợi ý:** HTTP 202 có thể chỉ xác nhận tiếp nhận tác vụ. Cần kiểm tra kết quả thực thi theo quy trình và tránh tuyên bố hoàn thành khi chưa được xác minh.

**Câu 6.** Vì sao phải lưu mã quy tắc và phiên bản tính hạn, ngoài ngày hạn cụ thể?

**Gợi ý:** Để giải thích cơ sở phép tính, kiểm tra thay đổi quy định, xử lý ngoại lệ và chứng minh deadline không bị sửa tùy tiện.

**Câu 7.** Mục tiêu nội bộ là 15 ngày, thời hạn pháp lý áp dụng được xác định là khác. Chỉ số nào cần theo dõi?

**Gợi ý:** Theo dõi cả hai nhưng phân biệt; hạn nội bộ giúp lập kế hoạch, không thay thế nghĩa vụ pháp lý.

**Câu 8.** Một yêu cầu xóa đã được giải quyết ở database chính nhưng bản sao QA còn dữ liệu thật. Tại sao phải xét bản sao?

**Gợi ý:** Bản đồ dữ liệu và phạm vi quyền có thể bao gồm môi trường non-production; phải đánh giá xử lý bản sao theo điều kiện thực tế.

**Câu 9.** Một người không có tài khoản gửi yêu cầu về dữ liệu nhận gián tiếp. Hệ thống có nên bỏ yêu cầu vì không có user ID?

**Gợi ý:** Không. Cần tiếp nhận, xác minh tương xứng và tra cứu trong các nguồn liên quan theo quyền áp dụng.

**Câu 10.** Khi nào nên đánh dấu `overdue`?

**Gợi ý:** Khi đã vượt hạn liên quan được tính theo quy tắc hợp lệ mà nghĩa vụ tương ứng chưa được đáp ứng; không dựa vào nhãn trạng thái công việc đơn thuần.

**Câu 11.** Vì sao không được tự động xóa yêu cầu quá hạn khỏi dashboard?

**Gợi ý:** Cần giữ khả năng khắc phục, giải trình và phân tích nguyên nhân; ẩn ticket có thể che vi phạm hoặc nghĩa vụ chưa được thực hiện.

**Câu 12.** Vì sao hồ sơ theo dõi yêu cầu quyền cũng cần chính sách lưu giữ và phân quyền?

**Gợi ý:** Nó có thể chứa thông tin nhạy cảm, giấy tờ xác minh và nội dung quyền; cần thu tối thiểu, bảo vệ, lưu/xóa theo mục đích và nghĩa vụ.

## 20. Checklist theo dõi thời hạn và trạng thái

Trước khi vận hành hoặc đóng một yêu cầu quyền chủ thể dữ liệu, kiểm tra:

- [ ] Đã ghi ngày/giờ và kênh **tiếp nhận thực tế**, tách biệt với ngày tạo ticket.
- [ ] Đã xác định chủ thể/người đại diện và áp dụng mức xác minh tương xứng.
- [ ] Đã phân loại loại quyền, mục đích, phạm vi và các nhánh yêu cầu độc lập khi cần.
- [ ] Đã xác định luật, vai trò, lãnh thổ và quy tắc thời hạn áp dụng.
- [ ] Đã lưu mã/phiên bản quy tắc, cách tính hạn, múi giờ và ngày hạn đã xác nhận.
- [ ] Không tự dùng trạng thái chờ để tạm dừng hay gia hạn hạn pháp lý.
- [ ] Nếu có thay đổi/gia hạn hợp lệ, đã ghi căn cứ, quyết định, hạn trước/sau và thông báo khi cần.
- [ ] Có chủ hồ sơ tổng, người xử lý từng nhánh và người nhận leo thang.
- [ ] Trạng thái hồ sơ, quyết định, thực thi và giao tiếp được theo dõi riêng.
- [ ] Các tác vụ có đầu ra, hạn nội bộ và bằng chứng cần thiết.
- [ ] Có cảnh báo trước hạn, báo cáo quá hạn và quy trình leo thang rõ.
- [ ] Đã lập bản đồ database, log, cache, queue, backup, QA/dev và bên nhận liên quan khi cần.
- [ ] Đã phân biệt tác vụ tiếp nhận, báo đã xử lý và **đã kiểm chứng** thực thi.
- [ ] Có cách xử lý yêu cầu trùng, bổ sung, mở lại hoặc thay đổi phạm vi mà không làm mất lịch sử.
- [ ] Các thông báo tiếp nhận, yêu cầu bổ sung, quyết định và phản hồi được ghi mốc.
- [ ] Phản hồi cho người yêu cầu chính xác về kết quả và các ngoại lệ/giới hạn áp dụng.
- [ ] Không đánh dấu hoàn tất chỉ vì một nhánh hoặc một service báo thành công.
- [ ] Hồ sơ yêu cầu, dữ liệu xác minh và log có quyền truy cập, thời hạn lưu/xóa phù hợp.
- [ ] Có cơ chế phát hiện trạng thái cũ tái xuất hiện sau retry, đồng bộ hoặc khôi phục.
- [ ] Có rà soát hiệu quả quy trình bằng tỷ lệ đáp ứng hạn, tồn đọng, mở lại và sai lệch thực thi.
- [ ] Những hoạt động cần đánh giá tác động/quy định riêng đã được chuyển đúng đầu mối.
- [ ] Các phần việc còn tồn sau phản hồi đã được giao chủ sở hữu, hạn theo dõi và biện pháp khắc phục phù hợp.

Checklist hỗ trợ điều phối và kiểm tra; **không thay thế phân tích pháp lý, đánh giá quyền và xác minh hệ thống thực tế**.

## 21. Kết luận

**Theo dõi thời hạn và trạng thái là cơ chế bảo đảm một yêu cầu quyền không bị thất lạc giữa các nhóm và không bị coi là hoàn thành chỉ vì ticket chuyển sang màu xanh.** Cần quản lý đồng thời mốc nhận, hạn áp dụng, trạng thái công việc, quyết định, kết quả thực thi, bằng chứng và phản hồi cho người có dữ liệu.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, quy trình này chỉ đáng tin cậy khi gắn với **bản đồ dữ liệu, mục đích và cơ sở xử lý, minh bạch, giảm thu, Privacy by Design, quyền của chủ thể, quản lý bên nhận, lưu giữ và xóa**. Một hệ thống cảnh báo tốt giúp giảm trễ hạn, nhưng không thay thế người có trách nhiệm đánh giá yêu cầu và xác minh kết quả.

**Mỗi khi mở hồ sơ yêu cầu quyền, hãy hỏi: “Mốc nhận nào đúng, hạn được tính theo quy tắc nào, ai sở hữu bước tiếp theo, phần nào thật sự đã hoàn thành và người yêu cầu cần được biết điều gì?”**
