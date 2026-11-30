# Quyền rút lại đồng ý

> **Chương:** Quyền của chủ thể dữ liệu  
> **Phạm vi:** Quyền của cá nhân được rút lại sự đồng ý đã đưa ra cho một hoạt động xử lý dữ liệu cá nhân; cách thiết kế giao diện, hệ thống, bằng chứng và quy trình để việc rút lại có hiệu lực trong thực tế. Bài học liên hệ với Privacy by Design, giới hạn mục đích, tối thiểu hóa dữ liệu, minh bạch, chia sẻ với bên xử lý, thời hạn lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.
>
> **Lưu ý pháp lý:** Quy tắc cụ thể khác nhau theo luật áp dụng, loại dữ liệu, cách thu thập đồng ý và đối tượng dữ liệu. Bài học dùng **Điều 7(3) GDPR** như một ví dụ có quy định rõ: có thể rút lại sự đồng ý bất cứ lúc nào; rút lại không ảnh hưởng tính hợp pháp của việc xử lý dựa trên đồng ý trước thời điểm rút lại; người dùng được thông tin về quyền đó trước khi đồng ý; việc rút lại phải dễ như việc đưa ra đồng ý. Khi triển khai ở Việt Nam hoặc thị trường khác, cần đối chiếu quy định và điều kiện thực tế đang có hiệu lực, không sao chép nguyên quy tắc một khu vực pháp lý.

## Mục tiêu học tập

Hoàn thành bài này, người học có thể:

1. Giải thích **quyền rút lại đồng ý (withdrawal of consent)** và phân biệt với **từ chối ngay từ đầu**, **quyền phản đối**, **hủy đăng ký tiếp thị**, **yêu cầu xóa dữ liệu** và **đóng tài khoản**.
2. Xác định **mục đích xử lý nào đang thực sự dựa trên đồng ý**, thay vì ngừng tùy tiện các hoạt động có căn cứ xử lý độc lập hoặc tiếp tục xử lý một mục đích đã bị rút lại.
3. Thiết kế trải nghiệm **dễ tìm, dễ hiểu, dễ thao tác** để rút lại theo từng mục đích, không buộc người dùng trải qua các rào cản không cần thiết.
4. Mô hình hóa trạng thái và sự kiện `GRANT`, `DENY`, `WITHDRAW` với bằng chứng thời gian, phiên bản nội dung, phạm vi và thứ tự có thể kiểm chứng.
5. Điều phối yêu cầu rút lại qua API, SDK, event broker, cache, batch job, hệ thống tiếp thị, warehouse và nhà cung cấp mà không để sự kiện cũ ghi đè trạng thái mới.
6. Quản lý dữ liệu đã thu trước đó, dữ liệu dẫn xuất, bản sao, retention và yêu cầu xóa theo **mục đích, căn cứ và nghĩa vụ áp dụng**.
7. Thiết kế kiểm thử, quan sát và phản hồi nhằm chứng minh các luồng sử dụng dữ liệu dựa trên đồng ý đã dừng đúng phạm vi.

## 1. Tình huống mở đầu: bấm “Tắt” nhưng hệ thống vẫn gửi dữ liệu

Một nền tảng học trực tuyến có tính năng cá nhân hóa dựa trên lịch sử học. Người dùng A đã bật lựa chọn “Cho phép dùng tiến độ học để gợi ý khóa học”. Sau đó, A vào **Cài đặt → Quyền riêng tư** và tắt lựa chọn này.

Ứng dụng hiển thị “Đã tắt thành công”, nhưng:

- `Recommendation Service` vẫn nhận sự kiện tiến độ từ message broker.
- Một số tác vụ gợi ý đã nằm trong hàng đợi và tiếp tục chạy.
- Kết quả cá nhân hóa cũ vẫn được trả về từ cache.
- Nhà cung cấp phân tích ngoài ứng dụng tiếp tục nhận sự kiện vì cấu hình SDK chưa đổi.
- Hệ thống ghi `user.consent=false` nhưng không biết false áp dụng cho **gợi ý**, **email tiếp thị** hay **phân tích hành vi**.
- Nhóm hỗ trợ nói “chúng tôi đã xóa dữ liệu” trong khi chưa có tác vụ xóa nào được thực hiện.

Vấn đề không chỉ là giao diện sai trạng thái. **Quyền rút lại đồng ý chưa được thực hiện xuyên suốt**, và lời giải thích cho người dùng không phản ánh đúng thực tế kỹ thuật.

> **Nguyên tắc cốt lõi:** Rút lại đồng ý phải ảnh hưởng đến hoạt động xử lý **dựa trên sự đồng ý đó**, theo phạm vi và thời điểm có hiệu lực. Một thay đổi giao diện hoặc một dòng database chưa đủ nếu những luồng xử lý liên quan vẫn tiếp tục hoạt động.

## 2. Rút lại đồng ý là gì?

**Rút lại đồng ý** là hành động của chủ thể dữ liệu chấm dứt việc cho phép tổ chức tiếp tục dựa vào **sự đồng ý đã đưa ra** để xử lý dữ liệu cho mục đích tương ứng, theo điều kiện pháp luật áp dụng.

Giả sử người dùng đã đồng ý nhận **email tiếp thị cá nhân hóa**. Khi rút lại sự đồng ý đó, tổ chức cần ngừng các hoạt động tiếp thị tương ứng dựa trên consent trong phạm vi có hiệu lực. Nếu email vẫn được sử dụng cho **đăng nhập tài khoản** hoặc **gửi chứng từ giao dịch** trên một căn cứ xử lý **độc lập và hợp lệ**, không thể suy rằng mọi việc sử dụng địa chỉ email phải dừng ngay.

### 2.1. Ba đặc tính cần hiểu

**Có phạm vi:** rút lại gắn với mục đích hoặc phần lựa chọn mà người dùng đã cho phép. Không được coi một consent dành cho gợi ý trong ứng dụng là đồng ý cho mọi hoạt động tiếp thị.

**Có hiệu lực theo thời gian:** cần xác định thời điểm tiếp nhận và áp dụng yêu cầu. Trong ví dụ GDPR, việc rút lại không tự làm cho hoạt động xử lý trước đó trở thành không hợp pháp nếu khi ấy có sự đồng ý hợp lệ; việc tiếp tục xử lý sau rút lại cần được đánh giá theo các điều kiện áp dụng.

**Cần thực thi:** chính sách và hệ thống phải ngăn xử lý mới không còn đủ điều kiện, xử lý dữ liệu/bản sao hiện có phù hợp và điều phối các bên nhận liên quan.

### 2.2. Rút lại không giống quyền xóa dữ liệu

| Hành động | Tập trung vào điều gì? | Ví dụ |
| --- | --- | --- |
| **Không đồng ý ngay từ đầu** | Người dùng chưa cho phép một mục đích dựa trên consent | Bỏ chọn phân tích hành vi tùy chọn khi đăng ký. |
| **Rút lại đồng ý** | Ngừng dựa trên một consent đã có cho mục đích tương ứng | Tắt cá nhân hóa sau ba tháng sử dụng. |
| **Phản đối xử lý** | Quyền phản đối hoạt động xử lý theo những căn cứ/điều kiện luật định | Phản đối lập hồ sơ hoặc tiếp thị trực tiếp khi có quyền áp dụng. |
| **Hủy nhận quảng cáo** | Chấm dứt liên hệ tiếp thị theo kênh/phạm vi được chọn | Nhấn “Hủy đăng ký” trong email quảng cáo. |
| **Yêu cầu xóa** | Xử lý dữ liệu hiện đang được giữ theo điều kiện và ngoại lệ áp dụng | Yêu cầu xóa thông tin không còn căn cứ lưu giữ. |
| **Xóa hoặc đóng tài khoản** | Kết thúc quan hệ tài khoản/sử dụng dịch vụ và xử lý dữ liệu liên quan | Đóng tài khoản học trực tuyến. |

Các hành động có thể liên quan nhưng **không thay thế nhau**. Một cú nhấn “Hủy nhận email” có thể đồng thời thể hiện rút lại consent tiếp thị nếu được thiết kế đúng phạm vi; tuy nhiên không tự đồng nghĩa với xóa lịch sử thanh toán hay đóng tài khoản.

## 3. Khi nào quyền rút lại áp dụng?

Trước khi thiết kế luồng rút lại, đội phát triển phải biết một hoạt động xử lý dựa trên **căn cứ hoặc điều kiện nào**. Không nên lập bảng “tất cả dữ liệu đều có consent” cho dễ lập trình.

### 3.1. Lập bản đồ mục đích và điều kiện xử lý

| Hoạt động minh họa | Mục đích | Câu hỏi cần kiểm tra |
| --- | --- | --- |
| Gợi ý khóa học cá nhân hóa tùy chọn | Dùng tín hiệu học để tạo đề xuất | Hoạt động này có thực sự dựa trên đồng ý? |
| Email tiếp thị của đối tác | Gửi quảng cáo qua email, có thể chia sẻ với bên nhận | Có yêu cầu consent/điều kiện truyền thông khác không? |
| SDK phân tích tùy chọn | Đo hành vi sử dụng ở mức chi tiết | Luật áp dụng và lựa chọn nào điều chỉnh SDK? |
| Lưu tiến độ để người dùng học tiếp | Thực hiện chức năng học tập đã yêu cầu | Có căn cứ xử lý độc lập hay thực sự dựa vào consent? |
| Gửi thông báo bảo mật thiết yếu | Bảo vệ tài khoản | Có thể là hoạt động không dựa trên consent tùy bối cảnh và luật áp dụng. |
| Lưu chứng từ giao dịch theo nghĩa vụ | Đối soát và nghĩa vụ pháp lý | Căn cứ/ngoại lệ giữ lại là gì, cần giữ phần nào? |

**Không suy từ tên nút hoặc loại dữ liệu ra căn cứ pháp lý.** Đội Privacy/Legal cần xác định theo luật áp dụng, bối cảnh và hồ sơ xử lý; Product và Engineering biến kết luận đó thành điều kiện kỹ thuật có thể kiểm thử.

### 3.2. Đừng “đổi căn cứ” một cách cơ hội

Nếu một tổ chức thu thập dữ liệu cho hoạt động tiếp thị **dựa trên consent**, khi người dùng rút lại không nên đơn giản đổi cột `legal_basis` từ `consent` sang `legitimate_interest` để tiếp tục chính hoạt động đó mà không có đánh giá riêng từ trước.

Một hoạt động khác, với **mục đích độc lập và căn cứ hợp lệ**, có thể tiếp tục theo điều kiện riêng. Nhưng không dùng điều đó làm lý do để vô hiệu hóa quyền rút lại của người dùng.

### 3.3. Đặc biệt với trẻ em hoặc đại diện

Một số trường hợp đồng ý ban đầu có thể được thực hiện bởi người đại diện hoặc cần các điều kiện riêng đối với trẻ em. Khi nhận rút lại, hệ thống phải xác minh **ai có thẩm quyền đưa ra yêu cầu ở thời điểm đó** theo luật áp dụng; không chỉ kiểm tra email có trùng với tài khoản hay không.

Quy trình không nên tạo thêm rào cản không hợp lý. Việc xác minh phải **tương xứng với rủi ro** và tránh thu thập giấy tờ nhạy cảm khi có phương thức phù hợp hơn.

## 4. Các nguyên tắc của trải nghiệm rút lại đồng ý

Theo ví dụ **Điều 7(3) GDPR**, rút lại phải dễ như việc đưa ra đồng ý. Điều này gợi ra yêu cầu thiết kế rất cụ thể: không nên cho người dùng đồng ý bằng một lần bấm nhưng buộc họ gọi điện, in biểu mẫu hoặc gửi nhiều tài liệu để rút lại nếu không có lý do hợp lệ.

### 4.1. Có thể tìm thấy ở nơi người dùng dự kiến

Khi mục đích là một tính năng tùy chọn trong ứng dụng, đường rút lại có thể xuất hiện tại:

- **Cài đặt → Quyền riêng tư → Lựa chọn dữ liệu**.
- Màn hình gợi ý cá nhân hóa, qua liên kết “Quản lý cách dùng dữ liệu”.
- Trang quản lý thông báo marketing.
- Bảng lựa chọn cookie/SDK khi áp dụng.
- Kênh liên hệ privacy hoặc cổng thực hiện quyền dữ liệu.

Tránh chỉ mô tả quyền rút lại trong một tệp PDF khó tìm hoặc yêu cầu người dùng phải biết thuật ngữ `consent withdrawal`.

### 4.2. Mô tả đúng điều sẽ dừng

**Chưa rõ:**

> “Rút lại mọi quyền xử lý.”

Câu này có thể làm người dùng nghĩ rằng tài khoản sẽ bị xóa ngay, mọi dữ liệu biến mất hoặc sản phẩm không còn hoạt động.

**Rõ hơn:**

> “Tắt gợi ý cá nhân hóa dựa trên lịch sử học. Từ khi lựa chọn được ghi nhận có hiệu lực, chúng tôi sẽ ngừng xử lý tiến độ học để tạo gợi ý cá nhân hóa theo sự đồng ý này. Việc lưu tiến độ để bạn tiếp tục học được quản lý riêng theo điều kiện áp dụng.”

Nếu có dữ liệu đã được tạo, cần giải thích kết quả nào có thể được loại bỏ, tính năng nào thay đổi và cách yêu cầu xóa dữ liệu đủ điều kiện.

### 4.3. Không dùng dark pattern

Những thiết kế đáng tránh:

- Nút **“Đồng ý”** rõ ràng nhưng nút **“Rút lại”** bị ẩn nhiều tầng.
- Khi rút lại phải trả lời hàng loạt câu hỏi marketing không cần thiết.
- Dùng cảnh báo gây sợ như “Bạn sẽ mất mọi dữ liệu và không thể dùng dịch vụ nữa” dù thực tế không phải thế.
- Tự đánh dấu lại một lựa chọn đã rút khi có phiên bản app mới.
- Mỗi lần mở cài đặt đều hiển thị dialog thúc ép đồng ý trở lại.
- Tắt một mục đích nhưng ứng dụng tiếp tục bật các SDK tương ứng một cách âm thầm.
- Từ chối cho gửi yêu cầu qua kênh đã dùng để đồng ý mà không có phương án tương đương phù hợp.

Sự minh bạch không chỉ nằm ở câu chữ, mà còn ở **trình tự màn hình, mặc định, vị trí nút và kết quả khi thao tác thất bại**.

## 5. Quản lý lựa chọn theo từng mục đích

Một người dùng có thể đồng ý với `in_app_recommendations` nhưng không đồng ý với `marketing_email`, và sau đó chỉ rút lại `optional_analytics`. Mô hình dữ liệu nên phản ánh lựa chọn **theo mục đích**, không có một cờ toàn cục `allow_all_data_use`.

### 5.1. Ví dụ bảng lựa chọn

| `purpose_id` | Nội dung hiển thị | Trạng thái giả định |
| --- | --- | --- |
| `in_app_recommendations` | Dùng tiến độ để gợi ý bài học tùy chọn | GRANTED |
| `marketing_email` | Dùng email và sở thích liên quan cho tiếp thị | WITHDRAWN |
| `optional_product_analytics` | Gửi sự kiện hành vi cho phân tích tùy chọn | DENIED |
| `partner_profile_share` | Chia sẻ hồ sơ với một đối tác xác định | NOT_SET |

Trạng thái `GRANTED` chỉ có ý nghĩa khi gắn với **phiên bản mục đích/nội dung** được xem là còn phù hợp, chủ thể đúng, sự đồng ý hợp lệ và điều kiện pháp luật áp dụng.

### 5.2. Mô hình trạng thái đề xuất

~~~mermaid
stateDiagram-v2
    [*] --> NOT_SET
    NOT_SET --> GRANTED: GRANT hợp lệ
    NOT_SET --> DENIED: DENY
    GRANTED --> WITHDRAWN: WITHDRAW
    DENIED --> GRANTED: GRANT mới hợp lệ
    WITHDRAWN --> GRANTED: GRANT mới hợp lệ
    GRANTED --> NEEDS_REVIEW: Mục đích hoặc notice đổi đáng kể
    NEEDS_REVIEW --> GRANTED: Lựa chọn mới được xác minh
    NEEDS_REVIEW --> DENIED: Từ chối hoặc không đủ điều kiện
~~~

Sơ đồ chỉ minh họa một state machine. `NEEDS_REVIEW` không phải trạng thái pháp lý chung cho mọi hệ thống; nó biểu thị ứng dụng chưa có kết luận rằng consent cũ bao phủ hoạt động hiện tại. Trong trường hợp cần consent mới, **không thực hiện xử lý tùy chọn chỉ vì vẫn giữ được cờ GRANTED cũ**.

### 5.3. Chọn đúng hành động

- `DENY`: người dùng chưa từng chấp thuận mục đích, chọn từ chối.
- `WITHDRAW`: người dùng **đã chấp thuận** và hiện rút lại.
- `GRANT`: người dùng chủ động đưa ra sự đồng ý hợp lệ ở thời điểm mới.
- `UPDATE_SCOPE` nếu hệ thống hỗ trợ: thay đổi lựa chọn cho một phần phạm vi, phải xác định chính xác phần được giữ và phần bị rút.

Các trạng thái khác nhau về lịch sử, dù khi xét **có được xử lý tiếp dựa trên consent hay không**, DENIED và WITHDRAWN có thể cùng dẫn tới chặn.

## 6. Khi nào việc rút lại được coi là có hiệu lực?

Một hành động có thể có nhiều mốc thời gian:

| Mốc | Ý nghĩa | Điều cần chú ý |
| --- | --- | --- |
| `clicked_at_client` | Thiết bị ghi nhận thời điểm nhấn rút lại | Đồng hồ máy có thể sai, hoạt động offline hoặc gửi lại. |
| `received_at_server` | Server nhận yêu cầu | Chưa chắc đã xác minh hoặc ghi bền. |
| `recorded_at_server` | Server ghi sự kiện rút lại vào nguồn tin cậy | Mốc kỹ thuật có thể kiểm chứng. |
| `effective_at` | Thời điểm quyết định rút lại được áp dụng theo chính sách/luật | Cần mô tả rõ; không chọn mốc chậm tùy tiện để tiếp tục xử lý. |
| `propagated_at` | Hệ thống downstream đã nhận thay đổi | Có thể trễ; cần kiểm soát xử lý trong thời gian chờ. |
| `enforced_at` | Một service đã chặn hoặc ngừng tác vụ liên quan | Mỗi service có thể có mốc khác nhau; phải giám sát. |

**Ví dụ:** A nhấn “Tắt cá nhân hóa” lúc 09:00:00, server xác nhận lúc 09:00:01, nhưng một event cũ được xử lý vào 09:00:05. Nếu consumer không kiểm tra trạng thái còn hiệu lực, có thể xảy ra xử lý không phù hợp sau mốc rút lại.

Cần thiết kế sao cho quyền được áp dụng **kịp thời theo yêu cầu luật và quy trình liên quan**, không lấy việc hệ thống mất nhiều giờ đồng bộ làm lý do mặc định cho phép xử lý tùy chọn.

### 6.1. Ưu tiên thời gian tin cậy

Lưu timestamp ở UTC, ví dụ `2026-11-30T02:00:01Z`, và sử dụng thời gian từ server đáng tin cậy làm căn cứ vận hành quan trọng. Thời gian client chỉ là tín hiệu bổ trợ; ứng dụng offline cần cơ chế xử lý rõ khi chưa thể xác nhận quyết định.

### 6.2. Khi hệ thống chưa xác định được trạng thái

Nếu một consumer không kiểm tra được nguồn trạng thái consent, nó không nên tự suy rằng hoạt động tùy chọn được phép. Với luồng phụ thuộc consent, có thể **tạm hoãn hoặc chặn** theo policy đã duyệt, sau đó xử lý lại khi xác minh được điều kiện.

Phương án `fail-open`, tiếp tục gửi dữ liệu khi hệ thống consent lỗi, có thể làm cho quyền rút lại chỉ tồn tại trên lý thuyết.

## 7. Bằng chứng của việc rút lại đồng ý

Một dòng `marketing_consent=false` không chứng minh người dùng đã rút lại vào lúc nào, có bao nhiêu dịch vụ đã dừng và sự kiện có bị ghi đè hay không.

### 7.1. Lưu sự kiện thay vì chỉ lưu cờ

Ví dụ một event đã được kiểm tra từ server:

~~~json
{
  "event_id": "consent-event-example-002",
  "subject_ref": "learner-demo-204",
  "purpose_id": "marketing_email",
  "action": "WITHDRAW",
  "previous_choice": "GRANTED",
  "new_choice": "WITHDRAWN",
  "purpose_version": "2.0",
  "notice_version_of_prior_grant": "3.0",
  "channel": "account_privacy_settings",
  "server_recorded_at": "2026-11-30T02:00:01Z",
  "effective_at": "2026-11-30T02:00:01Z",
  "revision": 18,
  "idempotency_key": "request-demo-220",
  "processing_result": "COMMITTED"
}
~~~

Các ID và thời điểm trên chỉ là **dữ liệu giả**. Không bắt buộc lưu đúng tất cả trường trong mọi tổ chức. Thông tin về phiên bản grant trước giúp hiểu phạm vi lựa chọn đã có, nhưng bản văn và định nghĩa mục đích tương ứng phải được lưu/tra cứu ở nơi có kiểm soát.

### 7.2. Ledger và trạng thái hiện tại có vai trò khác nhau

| Thành phần | Vai trò |
| --- | --- |
| **Consent event ledger** | Lưu trình tự `GRANT`, `DENY`, `WITHDRAW` và những thay đổi có ý nghĩa; phục vụ giải trình. |
| **Current choice projection** | Cung cấp trạng thái hiện tại cho đúng `subject × purpose × scope` để service quyết định nhanh. |
| **Notice/purpose registry** | Lưu các phiên bản nội dung và phạm vi consent đã hiển thị. |
| **Processing policy registry** | Gắn mục đích với căn cứ, dữ liệu được dùng, bên nhận và yêu cầu kiểm tra runtime. |
| **Outbox / change stream** | Thông báo trạng thái mới tới các bên liên quan, có retry và idempotency. |

Projection bị chậm có thể khiến hệ thống dùng trạng thái cũ. Cần một nguồn sự thật authoritative và cơ chế đối soát. Một bản ghi ledger ở trạng thái WITHDRAWN **không tự bảo đảm** mọi service đã dừng; phải có trạng thái thực thi.

### 7.3. Bảo vệ bằng chứng rút lại

Bằng chứng có thể cần cho mục đích giải trình. Hạn chế ghi IP, GPS, user-agent toàn bộ hoặc video thao tác nếu không có nhu cầu thực sự. Lưu đủ để xác nhận **ai, mục đích gì, hành động gì, khi nào, phiên bản nào và kết quả nào**, cùng các dữ liệu cần thiết cho việc điều tra có căn cứ.

## 8. Luồng rút lại đồng ý từ giao diện đến backend

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant UI as Privacy Settings
    participant API as Consent API
    participant DB as Consent Ledger/Projection
    participant O as Transactional Outbox
    participant P as Purpose Policy Service
    participant C as Consumer / Vendor Workflow

    U->>UI: Chọn "Rút lại" cho mục đích X
    UI->>API: WITHDRAW(X), request_id, expected_revision
    API->>API: Xác thực chủ thể, mục đích và quyền
    API->>DB: Ghi WITHDRAW + server time + revision mới
    API->>O: Ghi sự kiện thay đổi cùng giao dịch
    DB-->>API: Commit thành công
    API-->>UI: Xác nhận trạng thái có hiệu lực
    O-->>P: Publish thay đổi có revision
    P-->>C: Đồng bộ trạng thái và chặn xử lý mới
    C-->>P: Kết quả thực thi, lỗi hoặc đang chờ
    P-->>API: Trạng thái đối soát khi cần
~~~

Sơ đồ nêu một phương án triển khai có tính nhất quán. Không phải mọi hệ thống cần tách thành nhiều service vật lý, nhưng **ý nghĩa từng bước** phải rõ: tiếp nhận, xác nhận, ghi bền, có hiệu lực, truyền trạng thái và thực thi.

### 8.1. Cần trả lời gì ngay cho người dùng?

Ứng dụng có thể xác nhận:

> “Bạn đã rút lại sự đồng ý cho mục đích gợi ý cá nhân hóa. Từ khi thay đổi được ghi nhận có hiệu lực, chúng tôi sẽ không tiếp tục xử lý dữ liệu cho mục đích đó dựa trên sự đồng ý này. Nếu cần xử lý dữ liệu đã lưu hoặc yêu cầu xóa, xem mục Quyền dữ liệu.”

Không nên tuyên bố **“đã xóa tất cả dữ liệu”** khi chưa có tác vụ hoặc bằng chứng xóa. Nếu đang có lỗi không thể xác nhận lựa chọn, phải nói rõ tình trạng và tránh kích hoạt các hoạt động tùy chọn chưa có điều kiện.

### 8.2. Rút lại phải tách khỏi chức năng bắt buộc

Nếu một tính năng thật sự **chỉ có thể hoạt động khi xử lý dữ liệu trên cơ sở đồng ý**, rút lại có thể làm tính năng đó ngừng hoạt động. Hệ thống cần giải thích tác động **trung thực và tương xứng**. Không lấy lý do đó để đe dọa khóa cả tài khoản hoặc dừng những chức năng độc lập vẫn có cơ sở phù hợp.

## 9. API và quy tắc kiểm tra quyền xử lý theo mục đích

Một endpoint giả định:

~~~http
POST /v1/privacy/choices/marketing_email/withdraw
Authorization: Bearer <access-token>
Idempotency-Key: request-demo-220
Content-Type: application/json

{
  "expected_revision": 17
}
~~~

Đây là **mô phỏng API**. Quyền truy cập phải được kiểm tra từ token/phiên thật, không chấp nhận tham số `subject_id` tùy ý để rút consent của người khác. Nếu người dùng không đăng nhập hoặc dùng cookie consent, phải có mô hình xác định chủ thể/phạm vi phù hợp và không ép lộ dữ liệu không cần.

### 9.1. Mã giả xử lý tại server

~~~text
function withdrawConsent(authContext, purposeId, requestId, expectedRevision):
    subject = resolveAuthorizedSubject(authContext)
    purpose = loadPurposeAndConsentPolicy(purposeId)

    assert requestId is well_formed
    assert purpose exists
    assert subject is allowed to manage this purpose

    previousResult = lookupIdempotentResult(subject, requestId)
    if previousResult exists:
        return previousResult

    within_transaction:
        current = lockChoice(subject, purposeId)
        if expectedRevision is set and current.revision != expectedRevision:
            return CONFLICT_WITH_CURRENT_STATE

        nextRevision = current.revision + 1
        recordConsentEvent(
            subject, purposeId,
            action = WITHDRAW,
            serverTime = nowUTC(),
            revision = nextRevision
        )
        updateCurrentChoice(subject, purposeId, WITHDRAWN, nextRevision)
        enqueueChoiceChanged(subject, purposeId, WITHDRAWN, nextRevision)

    return confirmedResult(nextRevision, WITHDRAWN)
~~~

Mã giả diễn đạt luồng, không phải thư viện an toàn sẵn dùng. Trong triển khai thực, cần xem trạng thái hiện tại chưa có grant, consent bị thay đổi scope, quyền đại diện, kiểm tra điều kiện và hành động idempotent. **Không buộc người dùng đồng ý lại hoặc nhập lý do rút** chỉ để thực hiện quyền nếu không có yêu cầu hợp lệ.

### 9.2. Kiểm tra tại điểm xử lý dữ liệu

~~~text
function sendOptionalMarketingEmail(job):
    policy = getApprovedPolicy("marketing_email")
    choice = getCurrentChoice(job.subjectRef, "marketing_email")

    if policy.isMissing or choice != validGrantFor(policy):
        return SKIPPED_NO_VALID_CONSENT

    if job.isStale or job.purposeDoesNotMatch(policy):
        return SKIPPED_INVALID_JOB

    return sendMinimalPayloadToApprovedProvider(job)
~~~

Ý tưởng chính: **đã được đưa vào queue không đồng nghĩa vẫn được phép gửi ở thời điểm thực hiện**. Consumer phải đánh giá tình trạng phù hợp ngay trước hành động phụ thuộc vào sự đồng ý, theo thiết kế và luật áp dụng.

## 10. Đảm bảo tính nhất quán khi có nhiều thiết bị và event đến trễ

Người dùng có thể rút lại trên điện thoại trong khi máy tính vẫn hiển thị trạng thái cũ, hoặc một lệnh GRANT cũ bị retry sau WITHDRAW.

### 10.1. Revision quan trọng hơn so sánh timestamp đơn thuần

Ví dụ:

~~~text
T1  Trên Web, trạng thái marketing_email revision=12 là GRANTED
T2  Trên Mobile, người dùng WITHDRAW; server commit revision=13
T3  Request GRANT cũ từ Web revision=12 mới đến do retry
T4  Server phát hiện expected_revision không còn phù hợp
T5  Server không ghi đè WITHDRAW bằng request cũ
T6  Web tải lại revision=13 và hiển thị trạng thái mới
~~~

Dùng `expected_revision`, khóa giao dịch/serialize theo `subject × purpose` hoặc phương án đồng thời tương đương. Không chỉ chọn event có timestamp lớn hơn do đồng hồ các thiết bị lệch nhau.

Một sự đồng ý **mới, chủ động và hợp lệ** sau thời điểm rút lại vẫn có thể được ghi nhận; điều cần chặn là **bản ghi cũ, retry hoặc thao tác tự động** giả làm consent mới.

### 10.2. Web, mobile và tài khoản chưa đăng nhập

- **Cùng tài khoản trên nhiều thiết bị:** có cơ chế đồng bộ hoặc kiểm tra lại trạng thái authoritative trước khi kích hoạt SDK/tác vụ.
- **Ẩn danh/cookie consent:** lựa chọn có thể chỉ gắn với một trình duyệt hoặc thiết bị; không tự đồng nhất với mọi thiết bị/tài khoản.
- **Người dùng đã đăng xuất hoặc đóng tài khoản:** thông tin về đường liên hệ và quyền vẫn phải dễ tiếp cận; xác minh khi cần theo mức rủi ro.
- **Ứng dụng offline:** không được báo thành công ở server khi request chưa tới; cân nhắc ngừng xử lý cục bộ tùy chọn ngay nếu có thể và đồng bộ quyết định khi kết nối lại.
- **A/B test hoặc đa ngôn ngữ:** lưu đúng nội dung và phiên bản lựa chọn đã hiển thị khi đưa ra đồng ý; withdrawal không nên lệ thuộc vào việc người dùng còn truy cập đúng phiên bản cũ.

## 11. Rút lại trên các service, SDK, event broker, queue và cache

Trong kiến trúc microservice, kết quả trên UI là bước đầu. Cần **data map** để xác định nơi nào đang xử lý dữ liệu dựa trên consent đó.

### 11.1. Bản đồ minh họa

~~~mermaid
flowchart TD
    U["Người dùng rút lại mục đích X"] --> API["Consent / Preference Service"]
    API --> LEDGER[("Event Ledger<br/>WITHDRAW + revision")]
    API --> PROJ[("Current Choice<br/>WITHDRAWN")]
    LEDGER --> OUT["Outbox / Event Broker"]
    PROJ --> POLICY["Enforcement Point<br/>kiểm tra quyền theo mục đích"]
    OUT --> SDK["Web / Mobile SDK config"]
    OUT --> JOB["Batch / Queue Worker"]
    OUT --> ANA["Analytics / Data Pipeline"]
    OUT --> REC["Recommendation Service"]
    OUT --> VEN["Vendor Coordinator"]
    POLICY --> JOB
    POLICY --> ANA
    POLICY --> REC
    SDK --> RECOVER["Đối soát / xác nhận"]
    JOB --> RECOVER
    ANA --> RECOVER
    REC --> RECOVER
    VEN --> RECOVER
    RECOVER --> REPORT["Kết quả thực thi<br/>và lỗi chưa hoàn tất"]
~~~

### 11.2. Bảng hành động theo thành phần

| Thành phần | Điều cần xem khi WITHDRAW | Bằng chứng phù hợp |
| --- | --- | --- |
| **Frontend SDK** | Ngừng thu/gửi sự kiện cho mục đích tùy chọn; xử lý bộ đệm chưa gửi | Trạng thái SDK và test mạng sau rút lại |
| **API Gateway** | Không cho endpoint phụ thuộc consent tiếp tục xử lý khi không đủ điều kiện | Test policy, log metadata tối thiểu |
| **Consumer** | Kiểm tra trạng thái trước xử lý, kể cả sự kiện retry/replay | `APPLIED` hoặc `SKIPPED_NO_CONSENT` kèm revision |
| **Queue / DLQ** | Không gửi việc tồn đọng trái với trạng thái mới | Số job đang chờ, xử lý dừng/hủy/thử lại |
| **Cache** | Dừng trả kết quả cá nhân hóa cũ khi hoạt động bị rút theo thiết kế và điều kiện áp dụng | Invalidation, policy check tại cache-read |
| **Analytics / Warehouse** | Ngừng ingest/biến đổi mới cho mục đích đã rút; đánh giá dữ liệu đã lưu | Kết quả pipeline, phạm vi xóa/giữ có điều kiện |
| **Notification / Marketing** | Không gửi chiến dịch tiếp thị khi không còn consent hợp lệ | Danh sách suppression, kết quả job và provider |
| **Vendor** | Đồng bộ yêu cầu dừng xử lý, xóa/hạn chế khi có nghĩa vụ liên quan | Vendor ticket và xác nhận theo hợp đồng |
| **Backup** | Bảo đảm sau restore không làm sống lại lựa chọn GRANTED cũ | Restore test và cơ chế replay/đối soát |

Cần phân biệt **tác vụ dừng xử lý tương lai** với **tác vụ xóa dữ liệu lịch sử**. Hai loại có thể liên quan nhưng có căn cứ, thời hạn và các bước xử lý khác nhau.

### 11.3. Event broker và tính chất gửi ít nhất một lần

Một event `consent.choice.changed` có thể được giao lại nhiều lần hoặc tới các consumer theo thứ tự khác nhau. Gói thay đổi nên chứa:

- `event_id` ổn định;
- `subject_ref` phù hợp;
- `purpose_id` và phạm vi;
- trạng thái mới;
- `revision` tăng theo khóa lựa chọn;
- mốc hiệu lực theo quy tắc đã duyệt;
- metadata cần thiết cho idempotency.

Consumer phải **bỏ qua event cũ** nếu đã áp dụng revision mới hơn, và xử lý lại event trùng mà không đảo trạng thái.

## 12. Thay đổi consent không nên kéo theo các hoạt động sai mục đích

Một lỗi quan trọng là dùng yêu cầu rút lại để **thu thập hoặc khai thác thêm dữ liệu**:

- Ghi lý do rút lại theo biểu mẫu bắt buộc không cần thiết.
- Dùng danh sách người rút lại để nhắm quảng cáo “mời bật lại”.
- Gửi sự kiện withdrawal chứa email và hồ sơ học cho mọi consumer.
- Đưa lịch sử lựa chọn của từng người vào dashboard marketing nội bộ.
- Bắt người dùng chat với sale trước khi cho phép rút lại.
- Thêm tracker mới trong trang cài đặt quyền riêng tư.

Đây có thể là **mục đích xử lý mới**, không tự được bao phủ bởi consent mà người dùng vừa rút lại.

### 12.1. Data minimization trong bằng chứng rút lại

Một thay đổi lựa chọn thường chỉ cần `subject_ref`, `purpose_id`, `revision`, `effective_at` và `event_id` để đồng bộ. Không tự cho phép payload kèm email, ngày sinh, IP và toàn bộ lịch sử học.

Bằng chứng chi tiết hơn nếu thật sự cần cho giải trình phải có mục đích, giới hạn quyền, thời hạn lưu và đánh giá tác động phù hợp.

## 13. Dữ liệu đã thu trước khi rút lại: giữ, xóa hay chuyển dạng?

Đây là phần dễ tạo kỳ vọng sai nhất.

### 13.1. Rút lại không làm mất hiệu lực hồi tố

Trong ví dụ GDPR Điều 7(3), rút lại **không làm mất tính hợp pháp của việc xử lý đã dựa trên consent hợp lệ trước thời điểm rút lại**. Tuy nhiên, điều đó **không có nghĩa được giữ và tái sử dụng vô hạn** dữ liệu đã thu.

Tổ chức vẫn cần đánh giá:

- Dữ liệu tiếp tục được giữ cho mục đích nào?
- Có còn căn cứ hoặc nghĩa vụ giữ hợp lệ sau khi không còn consent?
- Có yêu cầu xóa hoặc quyền khác áp dụng không?
- Dữ liệu có thể được ẩn danh hóa thực sự, tổng hợp phù hợp hoặc giảm chi tiết không?
- Có bên xử lý, bản sao dữ liệu, hồ sơ mô hình hoặc log nào liên quan?
- Có quyền/ngoại lệ nào khiến việc xóa hoặc hạn chế phải xử lý khác nhau?

### 13.2. Ba kịch bản minh họa

| Kịch bản | Hướng xử lý cần đánh giá | Điều không được giả định |
| --- | --- | --- |
| Dữ liệu chỉ có để phục vụ phân tích tùy chọn dựa trên consent, nay đã rút | Dừng xử lý mới; đánh giá xóa/ẩn danh hoặc căn cứ giữ còn áp dụng | Không tự nói “rút lại chỉ ngăn thu mới nhưng dữ liệu cũ được giữ mãi”. |
| Email phục vụ cả tài khoản và tiếp thị | Dừng tiếp thị theo consent; giữ phần cần cho tài khoản trên căn cứ độc lập nếu hợp lệ | Không xóa email tài khoản chỉ vì rút tiếp thị, cũng không tiếp tục tiếp thị bằng căn cứ đổi tùy tiện. |
| Bằng chứng một lần đồng ý và rút lại | Xem có cần giữ tối thiểu để giải trình và trong bao lâu theo luật áp dụng | Không giữ đầy đủ IP, GPS và lịch sử lựa chọn vô hạn chỉ vì gọi là audit. |

### 13.3. Bản sao, dữ liệu dẫn xuất và mô hình

Nếu một service tạo **gợi ý cá nhân hóa**, embedding, vector index hoặc điểm dự đoán từ tiến độ học, đó có thể vẫn là dữ liệu cá nhân khi liên kết với tài khoản. Khi rút consent cho mục đích tạo/khai thác kết quả đó, cần đánh giá việc **ngừng tạo, ngừng hiển thị, xóa/hạn chế kết quả đã lưu** và yêu cầu liên quan theo bối cảnh.

Không tự kết luận rằng “dữ liệu đã vào AI thì không thể làm gì” hoặc “mọi mô hình đều bắt buộc xóa toàn bộ”. Cần mô tả kiến trúc, dữ liệu nguồn, khả năng liên kết, mục đích và biện pháp đáp ứng các quyền theo luật áp dụng.

## 14. Phân biệt rút lại consent, quyền phản đối và yêu cầu xóa

Một giao diện privacy có thể gộp các tác vụ về một trang, nhưng backend nên **phân loại đúng căn cứ và nghĩa vụ**.

### 14.1. Ví dụ theo GDPR

| Tình huống | Cơ chế cần xem xét | Ý nghĩa thực hành |
| --- | --- | --- |
| Xử lý dựa trên consent, người dùng muốn dừng | **Rút lại đồng ý** theo Điều 7(3) | Không tiếp tục dựa vào consent đã rút cho mục đích tương ứng. |
| Xử lý dựa trên lợi ích hợp pháp/nhiệm vụ công, người dùng phản đối vì hoàn cảnh riêng | **Quyền phản đối** theo Điều 21(1) trong phạm vi áp dụng | Xem điều kiện và ngoại lệ riêng, không giả lập thành withdrawal. |
| Tiếp thị trực tiếp và cá nhân phản đối | Điều 21(2)–(3) GDPR | Ngừng xử lý cho mục đích tiếp thị trực tiếp khi có phản đối hợp lệ, theo quy định đó. |
| Dữ liệu không còn căn cứ/thuộc trường hợp có quyền xóa | **Quyền xóa** theo Điều 17 khi áp dụng | Đánh giá nghĩa vụ xóa và ngoại lệ, kể cả sau withdrawal trong trường hợp phù hợp. |

Các quy tắc trên là ví dụ **trong khuôn khổ GDPR**. Pháp luật Việt Nam và các khu vực khác có quy định riêng về đồng ý, rút lại, xóa, phản đối/hạn chế và điều kiện thực hiện. Cần xác định luật áp dụng trước khi xây SLA và logic quyết định.

### 14.2. Không ép người dùng hiểu thuật ngữ pháp lý

Người dùng có thể nói “Tôi không muốn hệ thống dùng tiến độ để gửi quảng cáo”. Đội Privacy cần xác định đây là rút lại, phản đối hay yêu cầu khác theo điều kiện thực tế, thay vì từ chối vì họ không ghi đúng từ “withdrawal”.

## 15. Cách tiếp nhận yêu cầu qua kênh hỗ trợ

Không phải ai cũng tìm được công tắc trên ứng dụng. Người đã đóng tài khoản, mất quyền đăng nhập hoặc dùng thiết bị không hỗ trợ có thể liên hệ đội Privacy.

### 15.1. Quy trình tổng quát

1. **Tiếp nhận:** ghi ID yêu cầu và thời gian, xác định mục đích cần dừng.
2. **Phân loại:** xác định yêu cầu rút consent hay cơ chế quyền khác, không suy theo câu chữ duy nhất.
3. **Xác minh phù hợp:** bảo đảm người yêu cầu có quyền đối với lựa chọn đó; giảm thủ tục và dữ liệu cần thu.
4. **Ghi quyết định:** cập nhật lựa chọn qua nguồn authoritative hoặc workflow được duyệt.
5. **Dừng xử lý:** chặn service, SDK, batch và bên nhận phù hợp.
6. **Đánh giá dữ liệu hiện có:** xác định phần phải xóa/hạn chế, phần giữ hợp lệ và ngoại lệ.
7. **Đối soát:** theo dõi lỗi, nhà xử lý chưa xác nhận và bản sao phụ trợ.
8. **Phản hồi:** giải thích kết quả thực tế, các tác vụ còn mở và cách gửi yêu cầu liên quan.
9. **Lưu hồ sơ tối thiểu:** ghi đủ bằng chứng theo mục đích và thời hạn được duyệt.

### 15.2. Không xác minh quá mức

Để dừng nhận email tiếp thị, không nên mặc định yêu cầu người dùng gửi ảnh căn cước hoặc mật khẩu. Cần chọn biện pháp chống giả mạo và lạm dụng tương xứng với hậu quả, luật và thiết kế thực tế.

Ngược lại, nếu một yêu cầu dẫn đến thay đổi đáng kể toàn bộ tài khoản hoặc lộ dữ liệu, cần xác minh thẩm quyền người gửi theo quy trình an toàn. Không cung cấp hồ sơ cá nhân cho bất kỳ ai chỉ biết địa chỉ email.

## 16. Phối hợp bên xử lý, đối tác và nhà cung cấp

Nền tảng có thể chuyển dữ liệu cho email service provider, analytics platform hoặc SDK bên thứ ba. Quyền rút lại phải được xét theo **vai trò và trách nhiệm của các bên**.

### 16.1. Các câu hỏi bắt buộc

- Bên nào quyết định mục đích xử lý, bên nào xử lý theo chỉ dẫn?
- Nhà cung cấp nhận những trường dữ liệu nào và giữ ở đâu?
- Có thể tắt mục đích cụ thể mà không phải tắt toàn bộ tài khoản?
- Khi rút lại, hệ thống **gửi thông báo ngừng xử lý** theo cách nào?
- Nhà cung cấp trả về **accepted**, **completed** hay **not applicable**?
- Có retry hoặc cơ chế đối soát nếu callback thất bại?
- Bên xử lý có bản sao trong log, cache, warehouse, backup hoặc các nhà thầu phụ không?
- Những nghĩa vụ xóa/hạn chế nào áp dụng và bên nào chịu trách nhiệm?

### 16.2. Các trạng thái cần phân biệt

| Trạng thái | Ý nghĩa |
| --- | --- |
| `WITHDRAWAL_RECORDED` | Tổ chức đã ghi sự kiện rút lại vào nguồn tin cậy. |
| `LOCAL_PROCESSING_BLOCKED` | Các service được kiểm soát nội bộ không tiếp tục xử lý theo consent đã rút. |
| `VENDOR_REQUEST_SENT` | Đã gửi yêu cầu tới bên nhận. |
| `VENDOR_REQUEST_ACCEPTED` | Vendor đã nhận; chưa tự chứng minh đã hoàn tất. |
| `VENDOR_CONFIRMED_APPLIED` | Có bằng chứng phù hợp rằng vendor đã áp dụng phạm vi yêu cầu. |
| `FOLLOW_UP_REQUIRED` | Còn tác vụ, lỗi hoặc ngoại lệ cần giải quyết. |

Không biến HTTP 202 từ vendor thành câu trả lời “mọi dữ liệu đã xóa”. Phản hồi phải phản ánh đúng mức độ hoàn tất và bản chất tác vụ.

## 17. Backup, retention và việc khôi phục trạng thái đã rút

Một bản backup có thể được chụp khi người dùng còn `GRANTED`. Nếu restore bản sao đó, projection cũ có thể được đưa trở lại, khiến system xử lý như chưa từng có WITHDRAW.

### 17.1. Kiểm soát cần có

- Lưu và bảo vệ nguồn sự kiện lựa chọn authoritative với quy tắc phục hồi.
- Sau restore, đối soát sự kiện và quyết định có hiệu lực **sau mốc backup** hoặc áp dụng cơ chế tương đương.
- Không khởi chạy ngay batch marketing/analytics tùy chọn trước khi trạng thái consent được kiểm tra lại.
- Có retention và quyền truy cập riêng cho ledger, projection, outbox và bản sao backup.
- Khi hết căn cứ giữ, dữ liệu liên quan cần được xóa/ẩn danh hoặc xử lý theo chính sách, ngoại lệ phù hợp.
- Thử nghiệm tình huống restore và ghi bằng chứng rút lại không bị đảo ngược.

### 17.2. Giới hạn lưu bằng chứng

Một consent event có thể cần được giữ để giải trình việc xử lý trước đó, nhưng **thời gian giữ phải dựa trên mục đích, nghĩa vụ và luật áp dụng**. Không đặt một con số chung cho mọi thị trường, không gọi sự kiện audit là “không bao giờ xóa” và không dùng ledger làm kho phân tích hành vi vô hạn.

## 18. Kiểm thử tính đúng đắn và độ tin cậy

Kiểm thử quyền rút lại không dừng ở việc bấm nút đổi màu.

| Tình huống | Kết quả cần kiểm tra |
| --- | --- |
| Người dùng chưa từng đồng ý và chọn “Từ chối” | Không phát sinh GRANT giả; hoạt động tùy chọn vẫn bị chặn. |
| Người dùng đã GRANT và thực hiện WITHDRAW | Ledger có event mới, projection chuyển trạng thái, service dừng theo mục đích đúng. |
| Rút một mục đích trong ba mục đích | Chỉ phạm vi liên quan bị ngừng; các mục đích khác được đánh giá độc lập. |
| Bấm WITHDRAW hai lần cùng request ID | Idempotent; không tạo hiệu ứng phụ không cần thiết. |
| Đồng ý trên Web rồi rút trên Mobile | Hai thiết bị đồng bộ/kiểm tra authoritative; không tự bật lại. |
| Event GRANT cũ tới sau WITHDRAW | Consumer dùng revision, không ghi đè trạng thái mới bằng request cũ. |
| Mất mạng trong lúc rút | UI không báo server đã xác nhận khi chưa có bằng chứng; xử lý tùy chọn cục bộ phù hợp. |
| Consent Service không sẵn sàng | Luồng xử lý phụ thuộc consent không tự cho phép vì không kiểm tra được. |
| Job marketing đã nằm trong queue | Worker kiểm tra lại trạng thái trước khi gửi. |
| SDK phân tích đã load | Dừng gửi sự kiện liên quan và xử lý buffer theo chính sách; kiểm tra network. |
| Cache chứa gợi ý cũ | Invalidate hoặc chặn hiển thị/xử lý theo policy được duyệt. |
| Nhà cung cấp API trả accepted | Ticket chưa tự chuyển thành completed nếu thiếu xác nhận/đối soát. |
| Dữ liệu dẫn xuất còn trong warehouse | Đánh giá nghĩa vụ xử lý dữ liệu lịch sử, không chỉ tắt ingest. |
| Restore snapshot cũ | Trạng thái WITHDRAWN có hiệu lực không bị đảo ngược. |
| Mục đích/notice được mở rộng | Không tự dùng grant cũ cho phạm vi mới khi điều kiện chưa được đánh giá. |
| Người dùng rút rồi đồng ý lại thật sự | Có sự kiện GRANT mới hợp lệ và phân biệt được với retry cũ. |
| Quyền đại diện/không đăng nhập | Xác minh tương xứng, không chặn quyền vì thiếu đường đăng nhập. |

### 18.1. Chỉ số vận hành

Các chỉ số nên đo **khả năng thực thi**, không chỉ số lần người dùng bấm:

- Tỷ lệ request withdrawal được ghi bền và trả xác nhận đúng.
- Độ trễ từ `effective_at` đến khi mỗi bên nhận dừng xử lý theo policy.
- Số job bị chặn do không còn consent hợp lệ.
- Số consumer đang chậm revision hoặc không nhận được event.
- Số tác vụ vendor chưa được xác nhận hoặc cần escalation.
- Số lần xử lý tiếp tục sau mốc rút lại được phát hiện qua audit.
- Tỷ lệ restore test giữ nguyên trạng thái rút.
- Số bản ghi bằng chứng vượt hạn lưu được duyệt.
- Tỷ lệ màn hình cho phép người dùng tìm và hoàn tất thao tác rút mà không cần trợ giúp.

Không đưa danh tính từng người rút lại vào dashboard marketing rộng. Dữ liệu vận hành cần được giảm chi tiết và phân quyền.

## 19. Privacy Impact Assessment đối với luồng rút lại

Hệ thống quản lý consent cũng xử lý dữ liệu cá nhân: danh tính, lựa chọn, thời điểm, thiết bị, kênh và các quan hệ giữa dịch vụ. Khi mở rộng nó, cần cân nhắc đánh giá tác động phù hợp.

### 19.1. Những thay đổi đáng xem xét

- Dùng một định danh chung để theo dõi lựa chọn xuyên nhiều sản phẩm.
- Thu thêm IP, GPS, device fingerprint hoặc lịch sử click để “chứng minh” withdrawal.
- Gửi event lựa chọn chi tiết sang nhà cung cấp bên ngoài.
- Tích hợp công nghệ quảng cáo, SDK hoặc AI sử dụng lựa chọn cho phân khúc hành vi.
- Thay đổi nơi lưu, thời hạn lưu hoặc cơ chế bất biến của ledger.
- Phục vụ trẻ em hoặc người có nhu cầu bảo vệ đặc biệt.
- Dùng một quyết định tổng quát để điều khiển nhiều mục đích có hệ quả rất khác nhau.
- Không thể thực hiện quyền khi hệ thống offline, backend lỗi hoặc vendor không phản hồi.

### 19.2. Ma trận rủi ro ví dụ

| Rủi ro | Hệ quả | Hướng giảm thiểu |
| --- | --- | --- |
| Withdrawal ghi vào UI nhưng không tới backend | Người dùng hiểu nhầm đã ngừng xử lý | Xác nhận từ server, trạng thái lỗi rõ, retry có kiểm soát. |
| Consent gộp nhiều mục đích | Người dùng không thể kiểm soát riêng | Tách purpose và policy cho từng hoạt động. |
| Consumer không kiểm tra revision | GRANT cũ ghi đè WITHDRAW | Nguồn authoritative, revision và kiểm thử đảo thứ tự. |
| Queue marketing tiếp tục gửi sau withdrawal | Xử lý không phù hợp với quyền đã thực hiện | Kiểm tra policy tại thời điểm gửi, suppression và đối soát. |
| Vendor không nhận thay đổi | Tiếp tục chia sẻ/sử dụng không phù hợp | Outbox, retry, xác nhận vendor, escalation và kiểm soát outbound. |
| Ledger giữ quá nhiều metadata thiết bị | Hình thành hồ sơ theo dõi người dùng | Tối thiểu hóa, phân quyền, hạn lưu và đánh giá mục đích. |
| Backup khôi phục trạng thái GRANTED | Quyền rút lại bị đảo ngược | Replay/đối soát trước mở job, kiểm thử restore. |
| Tuyên bố “đã xóa mọi thứ” khi chỉ ngừng thu | Giải thích sai, khó thực hiện quyền tiếp theo | Phân biệt stop processing với erase, lưu bằng chứng theo phạm vi. |

PIA/DPIA có thể có vai trò trong đánh giá rủi ro; việc đánh giá bắt buộc hay không tùy luật áp dụng, quy mô, loại dữ liệu và hoạt động thực tế.

## 20. Tình huống thực hành: từ một lượt rút lại tới nhiều hệ thống

### 20.1. Bối cảnh

Nền tảng học trực tuyến **LearningHub** (tên giả định) cung cấp:

- Gợi ý khóa học nội bộ dựa trên tiến độ (`in_app_recommendations`).
- Email tiếp thị (`marketing_email`).
- SDK phân tích sản phẩm tùy chọn (`optional_analytics`).
- Chức năng lưu tiến độ học để người dùng tiếp tục (`course_progress`) theo hồ sơ xử lý riêng.

Người dùng B từng đồng ý cho hai mục đích `in_app_recommendations` và `marketing_email`. Ngày 30/11/2026, B rút lại **marketing_email**, nhưng vẫn muốn sử dụng tính năng gợi ý và tiếp tục học.

Hệ thống có `Account Service`, `Learning Service`, `Consent Service`, `Notification Service`, `Event Broker`, `Marketing Vendor` và `Analytics Warehouse`.

### 20.2. Thiết kế chưa phù hợp

1. Tất cả lựa chọn lưu trong một trường `allow_personal_data`.
2. B rút marketing nhưng backend cập nhật toàn bộ lựa chọn thành false, gây lỗi gợi ý nội bộ.
3. Email tiếp thị vẫn nằm trong queue và vendor nhận trước khi có event rút lại.
4. Bấm “Hủy tiếp thị” yêu cầu gửi ảnh căn cước qua email.
5. Support trả lời “toàn bộ dữ liệu đã được xóa”, dù Learning DB vẫn lưu tiến độ và warehouse còn dữ liệu dẫn xuất.
6. Restore một bản backup cũ làm trạng thái `marketing_email` trở lại GRANTED.

### 20.3. Thiết kế đúng hướng

**Bước 1 — Xác định phạm vi:** tiếp nhận `WITHDRAW(marketing_email)`. Không suy rằng B muốn xóa tài khoản hoặc dừng `in_app_recommendations`.

**Bước 2 — Xác minh phù hợp:** B thao tác trong phiên đăng nhập hợp lệ, không yêu cầu giấy tờ không cần.

**Bước 3 — Ghi bền:** Consent Service ghi event với ID, `purpose_id`, `effective_at`, revision và bằng chứng tối thiểu.

**Bước 4 — Chặn runtime:** Notification Service kiểm tra mục đích và trạng thái trước mỗi lần gửi. Những job chưa đáp ứng điều kiện được bỏ qua hoặc xử lý theo quy trình.

**Bước 5 — Đồng bộ vendor:** gửi thay đổi qua cơ chế có retry và idempotency; theo dõi xác nhận thực sự của nhà cung cấp.

**Bước 6 — Xem dữ liệu lịch sử:** xác định dữ liệu marketing còn lưu ở đâu, quyền xóa/hạn chế và ngoại lệ áp dụng. Không xóa nhầm dữ liệu tiến độ phục vụ chức năng độc lập.

**Bước 7 — Kiểm thử restore:** consent rút lại không bị đảo ngược sau phục hồi và job tiếp thị không khởi chạy dựa vào snapshot cũ.

**Bước 8 — Phản hồi trung thực:** xác nhận đã ngừng mục đích tiếp thị theo phạm vi, phân biệt dữ liệu nào còn được xử lý cho mục đích khác và hướng dẫn quyền dữ liệu liên quan.

### 20.4. Tác vụ và trạng thái minh họa

| Task | Hệ thống | Mục tiêu | Trạng thái |
| --- | --- | --- | --- |
| T01 | Consent Service | Ghi WITHDRAW, revision 24 | APPLIED |
| T02 | Notification Service | Chặn gửi marketing mới | APPLIED |
| T03 | Pending Campaign Queue | Kiểm tra/dừng job còn chờ | APPLIED |
| T04 | Marketing Vendor | Đồng bộ rút lại và yêu cầu liên quan | AWAITING_CONFIRMATION |
| T05 | Analytics Warehouse | Đánh giá dữ liệu marketing lịch sử | IN_REVIEW |
| T06 | Learning Service | Giữ tiến độ nếu có căn cứ độc lập phù hợp | NOT_AFFECTED |
| T07 | Recommendation Service | Giữ lựa chọn gợi ý còn hiệu lực nếu đủ điều kiện | NOT_AFFECTED |

Không thể nói “mọi việc đã hoàn tất” nếu T04/T05 còn đang chờ. Tuy nhiên, tổ chức phải bảo đảm **không tiếp tục xử lý mới trái với rút lại đã có hiệu lực** trong khi chờ các tác vụ liên quan. Kết quả phản hồi cần phân biệt phạm vi dừng xử lý, tác vụ lịch sử đang xem xét và các ngoại lệ nếu có.

### 20.5. Câu hỏi tự luyện

1. Vì sao B không nên buộc tắt `course_progress` khi chỉ rút `marketing_email`?
2. Nếu marketing batch đã lấy danh sách người nhận trước giờ rút, worker cần kiểm tra gì trước lúc gửi?
3. Vì sao trạng thái `WITHDRAWN` trong một bảng chưa đủ bằng chứng vendor đã dừng?
4. Khi nào cần xóa dữ liệu marketing cũ, khi nào cần xét căn cứ/ngoại lệ giữ?
5. Làm sao bảo đảm GRANT cũ không ghi đè WITHDRAW khi sự kiện tới ngược thứ tự?
6. Vì sao yêu cầu ảnh giấy tờ cho thao tác unsubscribe có thể không tương xứng?
7. Nếu app offline khi B bấm rút, giao diện nên báo trạng thái nào và xử lý SDK cục bộ ra sao?
8. Cần kiểm thử những điểm nào sau khi restore backup cũ?

**Gợi ý:** tách mục đích, dùng nguồn trạng thái authoritative, revision, policy check tại điểm xử lý, đồng bộ bằng chứng và đối soát, giới hạn xác minh, xử lý dữ liệu đã thu theo căn cứ/retention riêng.

## 21. Checklist triển khai quyền rút lại đồng ý

### Quyền và giao diện

- [ ] Đã xác định rõ hoạt động nào thực sự dựa trên consent trong luật áp dụng.
- [ ] Mỗi mục đích có ID, phạm vi, thông báo và lựa chọn riêng phù hợp.
- [ ] Đường rút lại rõ, dễ tiếp cận, không khó hơn một cách không phù hợp so với đường đồng ý.
- [ ] Giao diện giải thích trung thực mục đích nào sẽ ngừng, tác động tới tính năng nào và quyền dữ liệu liên quan.
- [ ] Không yêu cầu lý do hoặc giấy tờ không cần thiết chỉ để được rút.
- [ ] Có phương án cho người mất đăng nhập, nhiều thiết bị và người đại diện khi áp dụng.

### Bằng chứng và hiệu lực

- [ ] Có event ledger và current projection được quản trị.
- [ ] Mỗi event có chủ thể, mục đích, hành động, thời điểm server, phiên bản và revision phù hợp.
- [ ] Có cơ chế idempotency, kiểm soát cập nhật đồng thời và chặn event cũ.
- [ ] Mốc có hiệu lực, ngữ nghĩa xác nhận và đường xử lý lỗi được xác định rõ.
- [ ] Hệ thống không xử lý tùy chọn theo chế độ cho phép mặc định khi không kiểm tra được consent.

### Hệ thống và chia sẻ

- [ ] Có data map liệt kê API, SDK, consumer, queue/DLQ, cache, warehouse và vendor liên quan.
- [ ] Mỗi service kiểm tra điều kiện tại điểm thực hiện những tác vụ phụ thuộc consent khi cần.
- [ ] Có cơ chế dừng/kiểm tra các job đang chờ, message replay và dữ liệu cache.
- [ ] Có outbox, retry, revision, xác nhận vendor và đối soát lỗi còn mở.
- [ ] Không gửi nhiều dữ liệu cá nhân hơn mức cần để thực hiện withdrawal.

### Vòng đời và giám sát

- [ ] Phân biệt **ngừng xử lý mới** với **xử lý/xóa dữ liệu lịch sử**.
- [ ] Đã xác định căn cứ giữ lại độc lập, quyền xóa, ngoại lệ và retention khi áp dụng.
- [ ] Có chính sách cho dữ liệu dẫn xuất, nhà cung cấp, log, backup và restore.
- [ ] Có test phản hồi sau rút, thiết bị khác, offline, queue tồn, GRANT cũ và restore.
- [ ] Có chỉ số độ trễ thực thi và số tác vụ chưa được xác nhận.
- [ ] Đã xem xét PIA/DPIA khi tăng liên kết dữ liệu hoặc rủi ro theo dõi.
- [ ] Người dùng được phản hồi đúng kết quả, không tuyên bố đã xóa những dữ liệu chưa được xử lý.

## Tài liệu tham khảo định hướng

- **GDPR — Regulation (EU) 2016/679:** [Điều 4(11), Điều 6, Điều 7(3), Điều 17 và Điều 21](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/). Phân biệt rút lại consent, quyền xóa và quyền phản đối trong phạm vi GDPR.
- **European Data Protection Board (EDPB):** [Guidelines 05/2020 on consent under Regulation 2016/679](https://www.edpb.europa.eu/our-work-tools/our-documents/guidelines/guidelines-052020-consent-under-regulation-2016679_en). Tài liệu hướng dẫn các điều kiện và việc rút lại consent trong khuôn khổ GDPR.
- **Việt Nam:** Luật Bảo vệ dữ liệu cá nhân số **91/2025/QH15** và các văn bản quy định chi tiết có hiệu lực tại thời điểm triển khai. Cần đối chiếu điều kiện đồng ý, quyền rút lại và nghĩa vụ của các bên theo phạm vi pháp luật thực tế, thay vì áp dụng nguyên các quy định GDPR.

Các dẫn chiếu là định hướng nghiên cứu, không thay thế việc xác định căn cứ và nghĩa vụ cụ thể của sản phẩm, tổ chức hay một giao dịch thực tế.

## Ghi nhớ

**Quyền rút lại đồng ý chỉ có giá trị khi một lựa chọn của người dùng trở thành giới hạn xử lý thực sự.** Hãy cho phép rút lại **dễ dàng, đúng từng mục đích**, ghi nhận **thời điểm và bằng chứng có thể kiểm tra**, rồi **ngăn xử lý tương lai** dựa trên consent đã rút ở tất cả đường dữ liệu liên quan. Tiếp tục đánh giá dữ liệu đã thu, dữ liệu dẫn xuất, bản sao và yêu cầu xóa theo **căn cứ, quyền và ngoại lệ áp dụng**; không đồng nhất withdrawal với xóa toàn bộ tài khoản. Privacy by Design biến nguyên tắc đó thành state machine, policy check, event revision, cơ chế đồng bộ vendor, retention và phản hồi trung thực cho chủ thể dữ liệu.
