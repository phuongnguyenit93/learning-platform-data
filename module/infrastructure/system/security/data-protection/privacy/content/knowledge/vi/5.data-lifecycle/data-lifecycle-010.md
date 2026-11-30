# Theo dõi thay đổi trạng thái của dữ liệu

**Chương:** Vòng đời dữ liệu  
**Module:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thiểu thu thập và thông báo minh bạch đến thực hiện quyền của chủ thể, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

Một học viên yêu cầu xóa dữ liệu sau khi đóng tài khoản. Ứng dụng hiển thị “Đã xóa”, nhưng bản ghi tiến độ vẫn nằm trong kho phân tích, một công cụ hỗ trợ vẫn giữ tệp đính kèm, còn nhà cung cấp email chưa nhận được lệnh ngừng xử lý. **Trạng thái hiển thị trên một màn hình không đủ để kết luận toàn bộ dữ liệu đã đi đến trạng thái tương ứng.**

Theo dõi thay đổi trạng thái của dữ liệu là việc xác định **trạng thái hiện tại**, ghi nhận **sự kiện và lý do khiến trạng thái thay đổi**, kiểm tra **ai hoặc hệ thống nào có quyền thực hiện thay đổi**, và lưu được **bằng chứng các bản sao đã được xử lý theo phạm vi yêu cầu**. Đây là một phần thiết yếu của Privacy by Design: mỗi dữ liệu cá nhân phải có mục đích xử lý, kiểm soát truy cập, thời hạn lưu và đường đi rõ ràng đến sửa đổi, hạn chế, xóa hoặc ẩn danh khi phù hợp.

> **Giới hạn pháp lý:** Bài học đưa ra mô hình kỹ thuật và quản trị mang tính tham khảo. Các quyền, điều kiện hạn chế xử lý, ngoại lệ xóa, nghĩa vụ lưu giữ, thời hạn phản hồi và yêu cầu chứng minh thực hiện phải được đối chiếu với pháp luật, hợp đồng và chính sách thực tế. Không nên coi một tên trạng thái trong phần mềm là kết luận rằng mọi nghĩa vụ pháp lý đã được hoàn thành.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **trạng thái dữ liệu (state)**, **sự kiện thay đổi (event)**, **hành động xử lý (operation)** và **bằng chứng hoàn thành (evidence)**.
2. Thiết kế một mô hình trạng thái phù hợp cho dữ liệu cá nhân, có các điều kiện chuyển trạng thái và điểm kiểm soát.
3. Ghi nhận lịch sử thay đổi bằng metadata, nhật ký kiểm toán và mã liên kết hoạt động mà không sao chép dữ liệu cá nhân quá mức.
4. Theo dõi trạng thái theo **từng mục đích xử lý, hệ thống và bản sao**, kể cả kho phân tích, cache, sao lưu và đối tác.
5. Ứng dụng mô hình vào yêu cầu của chủ thể dữ liệu, thay đổi sự đồng ý, chính sách lưu giữ, xóa dữ liệu và đánh giá rủi ro quyền riêng tư.

## 2. Trạng thái không đồng nghĩa với sự kiện

Trong hệ thống, cần trả lời bốn câu hỏi riêng:

| Khái niệm | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| **Trạng thái (state)** | Dữ liệu hiện đang ở tình trạng quản trị hoặc xử lý nào? | `ACTIVE`, `RESTRICTED`, `ARCHIVED`, `PENDING_DELETION`. |
| **Sự kiện (event)** | Điều gì đã xảy ra khiến chúng ta cần đánh giá hoặc đổi trạng thái? | Người dùng rút đồng ý tiếp thị; thời hạn lưu hết; quản trị viên khóa tài khoản. |
| **Hành động (operation)** | Hệ thống hoặc con người phải thực hiện tác vụ gì? | Dừng gửi email, thu hồi quyền truy cập, xóa bản ghi, thu hồi bản sao xuất. |
| **Bằng chứng (evidence)** | Căn cứ nào chứng minh việc thay đổi đã được kiểm tra và hoàn tất trong phạm vi xác định? | Mã yêu cầu, phiên bản chính sách, kết quả job, xác nhận từ nhà cung cấp, log kiểm toán. |

Ví dụ, khi người dùng bấm “Xóa tài khoản”, hệ thống tạo ra **sự kiện** `ACCOUNT_DELETION_REQUESTED`. Đó chưa phải bằng chứng các bản ghi đã xóa. Sau khi xác minh và đánh giá yêu cầu, các bản ghi thuộc phạm vi hợp lệ có thể chuyển sang **trạng thái** `PENDING_DELETION`; worker thực hiện **hành động** xóa; trạng thái `DELETED` chỉ được ghi khi có **xác nhận** phù hợp cho đúng tập dữ liệu và hệ thống.

Một thay đổi trạng thái có thể là kết quả của nhiều sự kiện; một sự kiện cũng có thể dẫn đến các thay đổi khác nhau theo từng loại dữ liệu. Không nên đồng nhất “có yêu cầu” với “đã thực hiện” hoặc “tài khoản bị khóa” với “dữ liệu bị xóa”.

### Trạng thái theo thời điểm

Một bản ghi có thể ở trạng thái `ACTIVE` lúc 08:00, `RESTRICTED` lúc 09:00 và `ARCHIVED` lúc 11:00. Muốn điều tra một hành động sử dụng dữ liệu lúc 09:30, biết mỗi trạng thái hiện tại là chưa đủ: phải truy được **trạng thái có hiệu lực ở thời điểm xảy ra hành động** cùng sự kiện, chính sách và quyền truy cập khi đó.

Vì vậy, cần lưu cả **trạng thái hiện tại** để hệ thống thực thi nhanh và **lịch sử chuyển trạng thái** đủ tin cậy để kiểm toán, giải quyết yêu cầu và sự cố.

## 3. Xác định đúng đối tượng cần theo dõi

Câu hỏi “dữ liệu này đã bị xóa chưa?” chỉ có nghĩa rõ ràng khi xác định được **dữ liệu nào, của ai, phục vụ mục đích gì và ở hệ thống nào**.

| Đơn vị theo dõi | Ví dụ | Rủi ro nếu chỉ theo dõi ở mức đó |
|---|---|---|
| **Chủ thể dữ liệu** | Học viên có mã `learner_84`. | Một người có nhiều mối quan hệ và nhiều mục đích; xóa toàn bộ có thể sai phạm vi. |
| **Tài khoản hoặc định danh** | Tài khoản B2C và tài khoản B2B của cùng học viên. | Khóa một tài khoản chưa xử lý dữ liệu ở tài khoản/ngữ cảnh khác. |
| **Loại dữ liệu** | Email, điểm học tập, nhật ký truy cập, hóa đơn. | Mỗi loại có căn cứ và thời hạn lưu riêng; không thể áp dụng một trạng thái chung. |
| **Hoạt động/mục đích xử lý** | Dùng email để đăng nhập; dùng email để gửi tiếp thị. | Rút đồng ý tiếp thị không tự tạo căn cứ để xóa dữ liệu dùng cho một hoạt động khác còn hợp lệ. |
| **Bản ghi hoặc tập bản ghi** | Kết quả khóa PRIV-101 của một học viên. | Bản gốc có thể đã xóa nhưng bản sao ở BI hoặc dịch vụ ngoài vẫn tồn tại. |
| **Bản sao tại từng hệ thống** | DB giao dịch, cache, data lake, tệp xuất, backup, nhà cung cấp. | Trạng thái “deleted” ở hệ thống chính không chứng minh trạng thái ở các bản sao. |

**Thiết kế thực tế:** dùng một mã tham chiếu ổn định cho đối tượng cần quản trị, gắn với ngữ cảnh và hoạt động xử lý; theo dõi các bản sao hoặc các điểm lưu giữ liên quan bằng một danh mục dữ liệu và sơ đồ luồng. Mã tham chiếu ngẫu nhiên vẫn có thể là dữ liệu cá nhân nếu có thể liên kết trở lại chủ thể; hãy bảo vệ cả metadata.

Không nhất thiết tạo một bản ghi trạng thái riêng cho từng byte dữ liệu. Cấp độ phù hợp là nơi hệ thống có thể **xác định phạm vi, áp quy tắc và xác nhận chuyển trạng thái**: theo tập dữ liệu, phân vùng, bản ghi, chủ thể, mục đích hoặc bản sao, tùy kiến trúc.

## 4. Mô hình trạng thái tham khảo cho dữ liệu cá nhân

Không có một bộ trạng thái chuẩn duy nhất cho mọi sản phẩm. Mô hình dưới đây dùng để học cách thiết kế; trong triển khai cần chọn tên, điều kiện và mức chi tiết phù hợp với nghiệp vụ.

| Trạng thái | Ý nghĩa vận hành | Điều kiện và kiểm soát điển hình |
|---|---|---|
| **`REGISTERED`** — đã ghi nhận | Hệ thống đã tiếp nhận bản ghi hoặc đăng ký một tập dữ liệu; các điều kiện dùng dữ liệu cần được xác minh. | Xác định mục đích, nguồn, loại dữ liệu, căn cứ, quyền truy cập trước khi mở rộng xử lý. |
| **`ACTIVE`** — đang sử dụng | Dữ liệu đang được xử lý cho một hoặc nhiều mục đích đã được xác định, trong phạm vi cho phép. | Kiểm soát truy cập, giới hạn mục đích, giám sát, duy trì độ chính xác và lịch lưu giữ. |
| **`RESTRICTED`** — hạn chế xử lý | Một số hành động xử lý phải tạm dừng hoặc giới hạn do yêu cầu, tranh chấp độ chính xác, đánh giá tuân thủ hoặc điều kiện khác. | Chính sách phải nêu rõ hành động nào còn được phép; hạn chế xử lý không luôn đồng nghĩa cấm lưu giữ. |
| **`ARCHIVED`** — lưu trữ ít hoạt động | Dữ liệu không còn dùng cho quy trình thường ngày nhưng còn lý do phù hợp để giữ theo chính sách. | Tách quyền truy cập, hạn chế truy vấn/phân tích, xác định thời hạn và sự kiện kết thúc. |
| **`PENDING_DELETION`** — chờ xóa | Dữ liệu đã được xác định thuộc phạm vi cần xóa và các bước xóa đang được điều phối. | Ngừng sử dụng ngoài các hành động cần thiết, khóa phát sinh bản sao mới, theo dõi job và ngoại lệ. |
| **`DELETED`** — đã xóa trong phạm vi xác nhận | Hành động xóa/hủy đã được xác nhận đối với bản ghi hay bản sao xác định. | Lưu bằng chứng tối thiểu; không tuyên bố mọi hệ thống đã xóa nếu còn nơi chờ xử lý. |
| **`ANONYMIZED`** — đã ẩn danh theo đánh giá phù hợp | Dữ liệu được biến đổi để không thể nhận diện lại cá nhân bằng phương tiện có thể sử dụng hợp lý, trong bối cảnh áp dụng. | Cần đánh giá khả năng liên kết/tái nhận diện; xóa tên hay giả danh không tự đủ điều kiện. |

### Sơ đồ chuyển trạng thái

~~~mermaid
stateDiagram-v2
    [*] --> REGISTERED: Tiếp nhận dữ liệu
    REGISTERED --> ACTIVE: Đủ điều kiện xử lý
    REGISTERED --> PENDING_DELETION: Không có lý do giữ phù hợp
    ACTIVE --> RESTRICTED: Phát sinh yêu cầu hoặc điều kiện hạn chế
    RESTRICTED --> ACTIVE: Được phép tiếp tục theo kết quả đánh giá
    ACTIVE --> ARCHIVED: Hết nhu cầu sử dụng thường ngày
    RESTRICTED --> ARCHIVED: Chỉ được lưu giữ trong phạm vi phù hợp
    ARCHIVED --> ACTIVE: Có cơ sở tái sử dụng đã được đánh giá
    ACTIVE --> PENDING_DELETION: Đến hạn hoặc yêu cầu hợp lệ
    RESTRICTED --> PENDING_DELETION: Đủ điều kiện xóa
    ARCHIVED --> PENDING_DELETION: Hết thời hạn lưu hợp lệ
    PENDING_DELETION --> DELETED: Xóa và xác nhận đúng phạm vi
    PENDING_DELETION --> ANONYMIZED: Ẩn danh và xác nhận phù hợp
    DELETED --> [*]
    ANONYMIZED --> [*]
~~~

**Lưu ý:** các mũi tên là lựa chọn thiết kế, không phải quyền chuyển tự do. Chẳng hạn `ARCHIVED → ACTIVE` phải kiểm tra mục đích, căn cứ và phạm vi; `RESTRICTED → ACTIVE` cần xác nhận lý do hạn chế không còn áp dụng. Khi đang có yêu cầu xóa nhưng còn nghĩa vụ lưu giữ hoặc tranh chấp cần xem xét, không được tự đổi thành `DELETED` chỉ để hoàn tất một luồng giao diện.

### Các trạng thái trực giao cần quản lý riêng

Một mô hình duy nhất thường **không đủ** diễn tả toàn bộ thực tế. Có thể cần các thuộc tính độc lập:

- **Trạng thái đồng ý cho từng mục đích:** `GRANTED`, `WITHDRAWN`, `NOT_APPLICABLE`… Không lấy tình trạng đồng ý tiếp thị làm trạng thái chung cho cả hồ sơ.
- **Trạng thái yêu cầu của cá nhân:** `RECEIVED`, `VERIFYING`, `UNDER_REVIEW`, `IN_PROGRESS`, `COMPLETED`, `PARTIALLY_COMPLETED`, `CLOSED_WITH_REASON`… Đây là trạng thái **quy trình**, không phải trạng thái của dữ liệu.
- **Cờ giữ lại theo nghĩa vụ hợp lệ (legal hold / retention exception):** điều kiện hạn chế xóa đối với tập bản ghi xác định trong thời gian thích hợp; cần quyền thiết lập, rà soát và dỡ bỏ.
- **Trạng thái kỹ thuật của công việc đồng bộ/xóa:** `QUEUED`, `RUNNING`, `FAILED_RETRYABLE`, `VERIFIED`. Tác vụ thành công không mặc nhiên chứng minh mọi bản sao đã hoàn tất.

Các thông tin này liên kết với nhau nhưng không nên nhồi vào một cột `status` có hàng chục giá trị khó diễn giải.

## 5. Khi nào trạng thái phải thay đổi?

Một số sự kiện thường kích hoạt đánh giá và chuyển trạng thái:

| Sự kiện kích hoạt | Phạm vi cần xác định | Thay đổi có thể xảy ra | Ai cần phối hợp? |
|---|---|---|---|
| **Tạo tài khoản** | Thông tin đăng ký, mục đích dịch vụ, thông báo. | `REGISTERED → ACTIVE` nếu đủ điều kiện. | Product, Identity, Privacy khi cần. |
| **Rút đồng ý nhận tin** | Dữ liệu dùng cho tiếp thị, danh sách gửi, nhà cung cấp email. | Dừng xử lý tiếp thị; đổi trạng thái của mục đích này, không mặc nhiên xóa thông tin phục vụ dịch vụ. | Marketing, CRM, nhà cung cấp email, Privacy. |
| **Yêu cầu chỉnh sửa** | Bản ghi nguồn và các bản sao đang sử dụng. | Ghi nhận phiên bản đã sửa và lịch sử thay đổi; có thể tạm hạn chế xử lý nếu điều kiện phù hợp. | Data Owner, Support, các hệ thống đồng bộ. |
| **Yêu cầu hạn chế xử lý** | Hoạt động và trường dữ liệu mà quyền/điều kiện liên quan. | `ACTIVE → RESTRICTED` cho đúng phạm vi khi được xác nhận. | Privacy, nghiệp vụ, kỹ thuật. |
| **Yêu cầu xóa** | Người yêu cầu, tập dữ liệu, nghĩa vụ lưu và bên nhận. | Đánh giá, rồi `PENDING_DELETION → DELETED` theo từng nơi khi hợp lệ. | Privacy, Data Owner, Backend/SRE, đối tác. |
| **Hết thời hạn lưu** | Nhóm dữ liệu, mốc tính hạn, ngoại lệ. | `ACTIVE/ARCHIVED → PENDING_DELETION` khi không còn lý do giữ hợp lệ. | Data Owner, Legal/Privacy, kỹ thuật. |
| **Kết thúc hợp đồng** | Hồ sơ giao dịch, tài khoản, bản sao ở nhà cung cấp. | Vô hiệu hóa quyền, lưu trữ có kiểm soát hoặc xóa theo từng loại dữ liệu. | Account Owner, Legal, Security, các bên liên quan. |
| **Phát hiện xử lý sai mục đích** | Dữ liệu và luồng xử lý bị ảnh hưởng. | Tạm hạn chế xử lý, cô lập dữ liệu, đánh giá sự cố; không xóa chứng cứ một cách thiếu kiểm soát. | Security, Privacy, Incident Response, nghiệp vụ. |
| **Bắt đầu/kết thúc giữ lại hợp lệ** | Phạm vi bản ghi và lý do giữ. | Ngăn hoặc cho phép tiếp tục quy trình xóa, sau khi đánh giá điều kiện. | Legal/Privacy, Records Management, Data Owner. |

**Quy tắc:** sự kiện phát sinh là **đầu vào để đánh giá**, không phải luôn là lệnh chuyển trạng thái ngay. Một yêu cầu xóa có thể phải xác minh người yêu cầu và xem ngoại lệ; một lần rút đồng ý có thể ảnh hưởng một mục đích cụ thể mà không xóa được những bản ghi phải lưu hợp lệ.

## 6. Ghi nhật ký thay đổi: cần lưu gì?

Để điều tra và chứng minh một chuyển trạng thái, tối thiểu phải trả lời: **đối tượng nào, từ trạng thái nào sang trạng thái nào, khi nào, vì sao, bởi ai hoặc thành phần nào, dựa trên quy tắc nào và kết quả ra sao?**

| Thuộc tính | Ý nghĩa | Lưu ý bảo vệ dữ liệu |
|---|---|---|
| `event_id` | Mã duy nhất của sự kiện để chống trùng lặp. | Không dùng dữ liệu nhận diện trực tiếp làm ID nếu không cần. |
| `object_ref`, `scope` | Đối tượng và phạm vi: bản ghi/tập dữ liệu, ngữ cảnh, hệ thống, mục đích. | Mã giả vẫn có thể là dữ liệu cá nhân; cần giới hạn truy cập. |
| `from_state`, `to_state` | Trạng thái trước và trạng thái sau. | Phải khớp quy tắc chuyển trạng thái đã chốt. |
| `reason_code` | Lý do chuẩn hóa: hết hạn lưu, yêu cầu hợp lệ, sửa sai, thay đổi mục đích… | Giúp tìm kiếm, không cần ghi toàn bộ nội dung riêng tư. |
| `policy_ref`, `policy_version` | Chính sách và phiên bản làm căn cứ quyết định. | Cần truy được quy tắc tại thời điểm xảy ra thay đổi. |
| `actor` / `service_ref` | Người hoặc dịch vụ thực hiện, phê duyệt nếu cần. | Phân quyền và giới hạn thời hạn log; tránh công khai danh tính vận hành. |
| `recorded_at`, `effective_at` | Thời điểm ghi nhận và thời điểm có hiệu lực, thường dùng UTC. | Hai thời điểm có thể khác nhau; tránh sửa ngược lịch sử một cách âm thầm. |
| `correlation_id` | Liên kết nhiều sự kiện cùng một yêu cầu/quy trình. | Không đưa nội dung yêu cầu nhạy cảm trực tiếp vào ID. |
| `result`, `evidence_ref` | Thành công, thất bại, đang chờ; tham chiếu biên bản/job/xác nhận. | Nhật ký đủ chứng minh nhưng không nên chứa bản sao của toàn bộ dữ liệu bị xóa. |

Ví dụ một **sự kiện chuyển trạng thái** được ghi nhận sau khi đã kiểm tra điều kiện:

~~~json
{
  "event_id": "evt_a21f0",
  "object_ref": "learning_progress_ref_84",
  "purpose": "assigned_training",
  "system": "learning_service",
  "from_state": "ARCHIVED",
  "to_state": "PENDING_DELETION",
  "reason_code": "RETENTION_PERIOD_EXPIRED",
  "policy_ref": "TRAINING_RETENTION",
  "policy_version": "v3",
  "actor_type": "service",
  "actor_ref": "retention_scheduler",
  "correlation_id": "workflow_2ab9",
  "recorded_at": "2026-11-30T02:00:00Z",
  "effective_at": "2026-11-30T02:00:00Z",
  "result": "APPLIED",
  "evidence_ref": "decision_9c8e"
}
~~~

Các giá trị trên chỉ minh họa cấu trúc. Không nên dùng `object_ref` để suy ra danh tính mà không qua kiểm soát. Khi xóa dữ liệu cá nhân, có thể cần giữ **dấu vết xử lý tối thiểu** theo căn cứ hợp lệ để tránh xóa nhầm hoặc tái kích hoạt sai; việc giữ dấu vết cũng phải có mục đích, bảo mật và thời hạn phù hợp.

### Nhật ký bất biến và điều chỉnh sai sót

Nhật ký chuyển trạng thái cần chống sửa đổi trái phép. Một cách phổ biến là **ghi thêm sự kiện mới** thay cho sửa đè bản ghi cũ; có thể bổ sung các cơ chế phân quyền, lưu dấu truy cập, kiểm tra tính toàn vẹn và quản lý vòng đời log. Nếu sự kiện cũ có thông tin sai, ghi nhận sự kiện hiệu chỉnh/đính chính và dấu liên kết; không âm thầm xóa lịch sử khi việc giữ lịch sử còn hợp lệ.

Tuy vậy, “bất biến” không đồng nghĩa **lưu vĩnh viễn**. Nhật ký vẫn có thể chứa dữ liệu cá nhân và cần được quản lý theo mục đích, thời hạn, quyền của chủ thể và các nghĩa vụ thực tế.

## 7. Điều kiện chuyển trạng thái và quyền thực thi

Không phải mọi dịch vụ có quyền ghi bảng dữ liệu đều được phép tự thay đổi trạng thái quản trị. Nên định nghĩa **quy tắc chuyển** gồm trạng thái nguồn, trạng thái đích, lý do hợp lệ, quyền thực thi, điều kiện tiên quyết và bằng chứng cần có.

| Chuyển trạng thái | Điều kiện cần kiểm tra | Kiểm soát điển hình |
|---|---|---|
| `REGISTERED → ACTIVE` | Có mục đích, căn cứ và các điều kiện xử lý phù hợp. | Xác nhận nghiệp vụ/chính sách, cấp quyền tối thiểu. |
| `ACTIVE → RESTRICTED` | Có sự kiện hoặc quyết định hạn chế xử lý trong phạm vi xác định. | Chặn các tác vụ không còn được phép, lan truyền tới nơi sử dụng. |
| `RESTRICTED → ACTIVE` | Lý do hạn chế đã được giải quyết; tiếp tục xử lý có cơ sở hợp lệ. | Ghi nhận phê duyệt hoặc kết quả đánh giá và phiên bản chính sách. |
| `ACTIVE → ARCHIVED` | Không còn mục đích hoạt động thường ngày nhưng có lý do lưu phù hợp. | Tách hệ thống/quyền truy cập, cập nhật thời hạn lưu. |
| `ARCHIVED → ACTIVE` | Mục đích tái sử dụng được đánh giá, căn cứ và thông báo được đáp ứng khi cần. | Không mở lại tự động chỉ vì một hệ thống cần truy vấn lịch sử. |
| `ACTIVE/ARCHIVED → PENDING_DELETION` | Dữ liệu đến hạn hoặc thuộc yêu cầu xóa hợp lệ; kiểm tra ngoại lệ giữ lại. | Khóa cấp phát bản sao mới, tạo job có theo dõi và quyền thực thi rõ ràng. |
| `PENDING_DELETION → DELETED` | Đã thực thi và xác minh xóa cho **đúng phạm vi và hệ thống**. | Xác nhận kết quả, lỗi, các bản sao còn chờ; không ghi hoàn tất tổng thể quá sớm. |
| `PENDING_DELETION → ANONYMIZED` | Phương pháp ẩn danh phù hợp, đã đánh giá nguy cơ tái nhận diện và điều kiện áp dụng. | Kiểm thử tính không thể liên kết hợp lý, xóa hoặc bảo vệ dữ liệu bổ sung theo thiết kế. |

### Ví dụ quy tắc dạng giả mã

~~~text
function transition(objectRef, expectedVersion, targetState, reason, actor):
    current = loadState(objectRef)
    assert current.version == expectedVersion
    assert actor.isAuthorized(current.scope, targetState)
    assert transitionAllowed(current.state, targetState)
    assert reasonIsValid(current.scope, reason)

    decision = evaluatePolicy(
        purpose = current.purpose,
        retention = current.retentionRule,
        restrictions = current.restrictions,
        holds = current.applicableHolds,
        targetState = targetState
    )
    assert decision.allowsTransition

    atomic:
        saveState(objectRef, targetState, version = current.version + 1)
        appendAuditEvent(objectRef, current.state, targetState, reason, actor, decision)
        enqueueOutboxEvent(objectRef, targetState, current.version + 1)

    return transitionResultWithScopeAndEvidence()
~~~

Đây là giả mã mô tả **ý tưởng kiểm soát**, không phải hàm sẵn có. Các yêu cầu đáng chú ý:

- **Xác thực và phân quyền:** chỉ vai trò hoặc dịch vụ được giao mới thực hiện thay đổi nhạy cảm.
- **Kiểm tra điều kiện (guard):** không cho chuyển sai luồng hoặc vượt qua bước xem xét ngoại lệ.
- **Phiên bản dữ liệu / optimistic concurrency:** tránh hai tiến trình ghi đè trạng thái của nhau.
- **Thay đổi nguyên tử hoặc cơ chế đảm bảo tương đương:** trạng thái mới và thông tin kiểm toán không được lệch nhau do lỗi giữa các bước.
- **Outbox / cơ chế phát sự kiện đáng tin cậy:** trạng thái đã đổi phải có đường truyền đến các hệ thống liên quan, kể cả khi mạng lỗi.
- **Idempotency:** nhận lại cùng một lệnh không được gây xóa thêm dữ liệu ngoài phạm vi hay tạo trạng thái sai.

Đối với chuyển trạng thái không thể đảo ngược trong thực tế, ví dụ xóa dữ liệu, cần kiểm tra và ghi nhận phạm vi trước khi thực hiện. Phục hồi từ bản sao lưu sau khi xóa không nên âm thầm tái tạo dữ liệu trong trạng thái `ACTIVE`.

## 8. Theo dõi nhiều bản sao và nhiều hệ thống

Một bản ghi học tập có thể tồn tại trong cơ sở dữ liệu giao dịch, kho phân tích, bộ nhớ đệm, báo cáo xuất file và bản sao lưu. Các hệ thống không chuyển trạng thái cùng lúc, nhất là khi kết nối đối tác hoặc vận hành theo hàng đợi.

**Mô hình hai tầng hữu ích:**

1. **Trạng thái mong muốn (desired state)** cho một đối tượng hoặc hoạt động xử lý, ví dụ `PENDING_DELETION`.
2. **Trạng thái quan sát được (observed state)** tại từng hệ thống/bản sao, ví dụ `DELETED`, `WAITING_FOR_VENDOR`, `FAILED_RETRYABLE`.

Chỉ khi các thành phần **nằm trong phạm vi** có bằng chứng đạt yêu cầu, quy trình tổng hợp mới được kết luận hoàn tất trong phạm vi ấy.

~~~mermaid
flowchart TD
    A["Yêu cầu hoặc chính sách thay đổi trạng thái"] --> B["Bộ điều phối vòng đời: trạng thái mong muốn"]
    B --> C["DB giao dịch"]
    B --> D["Kho phân tích"]
    B --> E["Cache / chỉ mục tìm kiếm"]
    B --> F["Đối tác xử lý"]
    B --> G["Chính sách xử lý bản sao lưu"]
    C --> H["Kết quả / bằng chứng từng nơi"]
    D --> H
    E --> H
    F --> H
    G --> H
    H --> I{"Đủ bằng chứng cho phạm vi yêu cầu?"}
    I -->|"Có"| J["Xác nhận hoàn thành trong phạm vi"]
    I -->|"Chưa"| K["Giữ trạng thái đang xử lý, xử lý lỗi và ngoại lệ"]
    K --> B
~~~

### Ma trận trạng thái theo bản sao

| Nơi giữ dữ liệu | Điều cần theo dõi | Cách xác nhận có ý nghĩa |
|---|---|---|
| **Cơ sở dữ liệu chính** | Bản ghi và liên kết tham chiếu còn không; đã xóa logic hay xóa vật lý? | Kết quả thao tác, kiểm tra truy vấn phù hợp, ghi nhận version và phạm vi. |
| **Kho phân tích / data lake** | Bản sao, bảng dẫn xuất, dữ liệu dùng huấn luyện hoặc thống kê có liên kết cá nhân? | Job xử lý theo khóa/chủ thể, dữ liệu dẫn xuất cần cập nhật, kiểm tra các phân vùng bị ảnh hưởng. |
| **Cache / search index** | Giá trị cũ có tiếp tục được phục vụ hoặc tìm kiếm? | Xóa/expire cache, đồng bộ chỉ mục; kiểm tra không trả dữ liệu bị hạn chế hoặc xóa. |
| **File xuất / báo cáo** | File đã tải, gắn vào ticket, chia sẻ nội bộ hoặc đối tác nào? | Kiểm kê vị trí, đầu mối nhận và các biện pháp xử lý theo khả năng/điều kiện áp dụng. |
| **Nhà cung cấp** | Nhà cung cấp đã nhận và thực hiện chỉ dẫn trong phạm vi hợp đồng chưa? | Trạng thái yêu cầu, xác nhận thực hiện, kết quả kiểm tra và thời điểm hoàn tất. |
| **Bản sao lưu** | Bản sao lưu có thời hạn riêng; dữ liệu bị xóa có nguy cơ được phục hồi? | Quy tắc hết hạn, hạn chế khai thác dữ liệu trong backup và quy trình tái áp yêu cầu sau khôi phục. |

**Không hứa “đã xóa mọi nơi” khi chưa có bằng chứng.** Cần giải thích chính xác phạm vi và trạng thái còn chờ theo chính sách, quy định áp dụng. Một nhà cung cấp xác nhận đã xóa là bằng chứng đáng ghi nhận; mức độ kiểm chứng thêm phụ thuộc rủi ro, hợp đồng, năng lực kỹ thuật và yêu cầu thực tế.

### Đồng bộ bất đồng bộ và tình trạng xử lý một phần

Giả sử cơ sở dữ liệu đã xóa nhưng nhà cung cấp email chưa phản hồi. Trạng thái quy trình tổng thể có thể là `PARTIALLY_COMPLETED`; trạng thái bản sao DB là `DELETED`; trạng thái bên email là `WAITING_FOR_VENDOR`. Cần lưu **sự khác biệt** này để không gửi thông báo sai cho người dùng hoặc đóng yêu cầu sớm.

Trong môi trường eventual consistency, nên có hàng đợi, retry với giới hạn, cảnh báo, cơ chế xử lý dead-letter và tác vụ đối soát định kỳ. Đồng thời cần chặn việc **tái tạo bản sao** từ luồng sự kiện hoặc ETL cũ sau khi một yêu cầu xóa đã có hiệu lực.

## 9. Quyền của chủ thể dữ liệu và thay đổi mục đích xử lý

Thực hiện quyền riêng tư thường làm thay đổi trạng thái **quy trình**, **mục đích** và **dữ liệu** ở mức độ khác nhau:

| Yêu cầu / biến cố | Điều cần ghi nhận | Không nên suy diễn |
|---|---|---|
| **Truy cập dữ liệu** | Yêu cầu, xác minh, phạm vi tìm kiếm, kết quả cung cấp theo điều kiện áp dụng. | Không đồng nghĩa dữ liệu chuyển sang `ARCHIVED` hay `DELETED`. |
| **Chỉnh sửa dữ liệu** | Giá trị phiên bản mới và đồng bộ các nơi; nhật ký hiệu chỉnh đủ để truy vết. | Không tự xóa mọi lịch sử nếu còn lý do lưu hợp lệ. |
| **Rút đồng ý tiếp thị** | Ngừng hoạt động dựa trên sự đồng ý đã rút, đồng bộ lựa chọn tới các bên liên quan. | Không mặc nhiên xóa dữ liệu tài khoản hoặc chứng từ được xử lý với căn cứ khác. |
| **Hạn chế xử lý** | Phạm vi mục đích, thời điểm hiệu lực, hành động được phép và hệ thống chịu ảnh hưởng. | Không đồng nghĩa dữ liệu đã xóa hoặc phải ngừng mọi hoạt động lưu giữ trong mọi trường hợp. |
| **Xóa dữ liệu** | Kiểm tra danh tính, phạm vi yêu cầu, ngoại lệ, tác vụ từng hệ thống, kết quả xác nhận. | Không đánh dấu `DELETED` khi mới nhận yêu cầu. |
| **Ngừng hợp đồng/khóa tài khoản** | Chấm dứt quyền truy cập, xác định từng nhóm dữ liệu còn cơ sở lưu hay cần xóa. | Không đồng nghĩa mọi dữ liệu được xóa ngay hoặc giữ vĩnh viễn. |

**Ví dụ:** cùng một email được dùng cho đăng nhập và gửi tin tiếp thị. Sau khi người dùng rút đồng ý nhận tin, trạng thái **mục đích tiếp thị** phải được cập nhật và truyền tới nhà cung cấp gửi email theo điều kiện áp dụng. Email vẫn có thể phục vụ tài khoản hoạt động nếu có căn cứ phù hợp. Thiết kế một cột chung `user_status = DELETE` cho trường hợp này có thể làm hỏng cả chức năng đăng nhập và không giải quyết đúng yêu cầu tiếp thị.

### Legal hold và ngoại lệ lưu giữ

Một hồ sơ có thể đủ điều kiện xóa theo lịch thông thường nhưng đang phải giữ trong phạm vi cụ thể do nghĩa vụ hợp lệ. Khi đó, cần lưu **căn cứ, đối tượng, phạm vi, người quyết định, thời điểm rà soát và điều kiện dỡ bỏ** ngoại lệ; không tự “giữ tất cả” vô thời hạn. Sau khi ngoại lệ kết thúc, quy trình phải đánh giá lại thời hạn và hành động tiếp theo.

Việc ghi nhận ngoại lệ không có nghĩa mọi trường trong cùng hồ sơ đều cần giữ. Nguyên tắc giảm thiểu vẫn áp dụng khi xác định chính xác bản ghi và mục đích của việc giữ lại.

## 10. Theo dõi thời hạn lưu và điều kiện kết thúc vòng đời

**Thời hạn lưu giữ (retention period)** không chỉ là số ngày tính từ lúc tạo bản ghi. Một quy tắc thực tế cần biết:

- **Loại bản ghi và mục đích:** log kỹ thuật, tiến độ khóa học, hồ sơ giao dịch, ticket hỗ trợ hay hồ sơ nhân sự.
- **Mốc bắt đầu tính thời hạn:** ngày tạo, hoàn tất khóa học, đóng ticket, kết thúc hợp đồng hoặc mốc được chính sách quy định.
- **Thời gian hoặc tiêu chí kết thúc:** quyết định từ chính sách được phê duyệt, phù hợp luật và thỏa thuận áp dụng.
- **Ngoại lệ và ưu tiên:** nghĩa vụ giữ hợp lệ, yêu cầu đang chờ, tranh chấp, hạn chế xử lý.
- **Hệ thống và bản sao:** nơi lưu, bên nhận, bản xuất, cache, backup.
- **Đầu mối thực thi và xác nhận:** đội sở hữu dữ liệu, đội kỹ thuật, đơn vị pháp lý/quyền riêng tư khi cần.

Không nên gán giá trị “90 ngày” hay “7 năm” như một mặc định pháp lý cho mọi tập dữ liệu nếu chưa có chính sách và căn cứ được xác nhận.

### Quy trình hết hạn

~~~mermaid
flowchart LR
    A["Đọc lịch lưu giữ theo loại dữ liệu"] --> B["Xác định mốc đến hạn"]
    B --> C{"Có điều kiện được phép giữ thêm?"}
    C -->|"Có"| D["Ghi ngoại lệ, giới hạn xử lý, đặt lịch rà soát"]
    D --> C
    C -->|"Không"| E["Chuyển chờ xóa/ẩn danh phù hợp"]
    E --> F["Thực thi theo từng hệ thống/bản sao"]
    F --> G["Đối soát bằng chứng và xác nhận"]
~~~

Các tác vụ cần tránh điều kiện đua: một quy trình phân tích có thể đang tạo lại bản sao đúng lúc job xóa chạy. Trước khi kết luận hoàn tất, cần có cơ chế thông báo hoặc trạng thái ngăn hệ thống downstream tiếp tục tái nhập dữ liệu thuộc phạm vi xóa/hạn chế.

## 11. Ví dụ kỹ thuật: bảng trạng thái và bảng lịch sử

Đây là mô hình dữ liệu **minh họa**, không phải schema hoàn chỉnh cho một hệ quản trị cơ sở dữ liệu cụ thể.

~~~sql
-- Trạng thái hiện tại của một đối tượng trong một mục đích và phạm vi.
CREATE TABLE data_lifecycle_state (
    object_ref        VARCHAR(128) NOT NULL,
    purpose_code      VARCHAR(80)  NOT NULL,
    scope_code        VARCHAR(100) NOT NULL,
    state             VARCHAR(40)  NOT NULL,
    version           INTEGER      NOT NULL,
    policy_ref        VARCHAR(120) NOT NULL,
    changed_at_utc    TIMESTAMP    NOT NULL,
    PRIMARY KEY (object_ref, purpose_code, scope_code)
);

-- Lịch sử chuyển trạng thái được ghi thêm.
CREATE TABLE data_lifecycle_event (
    event_id          VARCHAR(128) PRIMARY KEY,
    object_ref        VARCHAR(128) NOT NULL,
    purpose_code      VARCHAR(80)  NOT NULL,
    scope_code        VARCHAR(100) NOT NULL,
    from_state        VARCHAR(40)  NOT NULL,
    to_state          VARCHAR(40)  NOT NULL,
    reason_code       VARCHAR(100) NOT NULL,
    actor_ref         VARCHAR(128) NOT NULL,
    policy_version    VARCHAR(40)  NOT NULL,
    correlation_id    VARCHAR(128) NOT NULL,
    occurred_at_utc   TIMESTAMP    NOT NULL,
    result_code       VARCHAR(40)  NOT NULL
);
~~~

Các cột và kiểu dữ liệu cần điều chỉnh theo cơ sở dữ liệu thật, bao gồm ràng buộc khóa ngoại nếu phù hợp, kiểm soát giá trị trạng thái, chính sách phân quyền, index và phương án bảo vệ log. Schema trên chưa chứa tất cả thông tin về bản sao, ngoại lệ, bằng chứng, retry và thời hạn lưu.

### Cập nhật có điều kiện để tránh ghi đè

Trong hệ thống thực tế, cập nhật có thể dùng điều kiện `version = expectedVersion` và `state = expectedState` trong một giao dịch. Nếu không có bản ghi được cập nhật, tiến trình phải đọc lại trạng thái và đánh giá xung đột, **không lặp lại lệnh một cách mù quáng**.

Các sự kiện phát qua queue nên có `event_id` hoặc khóa idempotency để consumer nhận trùng không tạo thay đổi sai. Nếu lưu trạng thái và phát message ở hai hệ thống, có thể dùng **transactional outbox** hoặc cơ chế bảo đảm tương đương để tránh tình trạng cập nhật DB thành công nhưng mất tín hiệu đồng bộ.

### Dữ liệu cá nhân trong audit log

Log chỉ nên lưu mã tham chiếu, mã lý do và thông tin cần chứng minh, thay vì sao chép tên, email, nội dung yêu cầu hoặc tệp đính kèm vào từng sự kiện. Cần kiểm soát ai tra được bảng ánh xạ, thời hạn giữ lịch sử và cách xử lý yêu cầu hợp lệ liên quan đến cả log.

## 12. Tình huống đầy đủ: xóa dữ liệu học viên trên nhiều hệ thống

**Bối cảnh giả định:** học viên Linh có tài khoản học cá nhân, nhận bản tin tiếp thị, từng gửi ticket và có tiến độ học được sao chép sang hệ thống BI. Ngày 30/11/2026, Linh yêu cầu ngừng nhận bản tin và xóa những dữ liệu đủ điều kiện, nhưng tổ chức vẫn cần đánh giá nghĩa vụ lưu đối với một số chứng từ giao dịch.

### Bước 1 — Tiếp nhận, xác minh và phân loại

Tạo mã quy trình `DSR-2026-011` và xác minh danh tính theo mức cần thiết. Lập phạm vi:

- Email tiếp thị và cấu hình nhận tin.
- Hồ sơ tài khoản, tiến độ học và dữ liệu suy luận gắn với Linh.
- Ticket hỗ trợ và tệp đính kèm.
- Chứng từ thanh toán hoặc giao dịch.
- Bản sao tại BI, cache, hệ thống email, bản sao lưu và các bên nhận khác nếu có.

Không vội gán cùng một kết quả cho mọi loại dữ liệu; ghi rõ hoạt động nào thuộc yêu cầu xóa, nơi nào còn căn cứ giữ và đối tượng nào cần đầu mối đánh giá.

### Bước 2 — Phân tách trạng thái theo mục đích và bản sao

| Dữ liệu / mục đích | Trạng thái ban đầu | Sự kiện và quyết định | Trạng thái sau xử lý dự kiến |
|---|---|---|---|
| **Email dùng cho bản tin** | Đang được dùng cho tiếp thị. | Linh rút đồng ý nhận tin; đồng bộ lựa chọn với nhà cung cấp. | Dừng xử lý tiếp thị và xử lý dữ liệu mục đích này theo điều kiện áp dụng. |
| **Tài khoản và tiến độ học** | `ACTIVE`. | Đánh giá yêu cầu xóa và các điều kiện giữ hợp lệ. | `PENDING_DELETION`, sau đó `DELETED` tại từng nơi được xác nhận. |
| **Hồ sơ ticket** | `ARCHIVED` hoặc còn được dùng để hỗ trợ. | Xem ticket có dữ liệu cần giữ và thông tin người thứ ba không. | Xóa, giới hạn hoặc tiếp tục giữ một phần có căn cứ tùy kết quả đánh giá. |
| **Chứng từ giao dịch** | `ARCHIVED`. | Xem nghĩa vụ lưu hoặc lý do giữ hợp lệ. | Tiếp tục lưu có giới hạn nếu đủ căn cứ; đặt thời điểm rà soát và hết hạn. |
| **Bản sao BI** | Có bản ghi đã đồng bộ trước đó. | Nhận yêu cầu xóa/ẩn danh theo phạm vi hợp lệ. | Chờ job xử lý, xác minh, cập nhật trạng thái từng tập dữ liệu dẫn xuất. |
| **Backup** | Chứa ảnh chụp dữ liệu tại thời điểm trước. | Áp chính sách chu kỳ lưu backup và ngăn phục hồi sai. | Theo dõi thời điểm hết hạn và quy trình tái áp xóa nếu khôi phục. |

**Sơ đồ trạng thái tổng thể** chỉ được đánh dấu hoàn tất sau khi các hệ thống trong phạm vi đã thực hiện và có bằng chứng phù hợp. Nếu BI thất bại, không được để màn hình người dùng khẳng định toàn bộ dữ liệu đã bị xóa.

### Bước 3 — Mẫu bảng tiến độ xác minh

| Hệ thống | Desired state | Observed state | Bằng chứng / bước tiếp |
|---|---|---|---|
| Identity DB | `DELETED` | `DELETED` | Có kết quả job và kiểm tra tham chiếu. |
| Learning DB | `DELETED` | `DELETED` | Đã kiểm tra bản ghi trong phạm vi và các tham chiếu chính. |
| Analytics / BI | `DELETED` hoặc ẩn danh phù hợp | `FAILED_RETRYABLE` | Cần chạy lại và xác minh dữ liệu dẫn xuất. |
| Email provider | Ngừng tiếp thị, xử lý dữ liệu phù hợp | `WAITING_FOR_VENDOR` | Đợi xác nhận và kiểm tra tránh gửi thêm. |
| Backups | Theo chính sách đã xác định | `RETENTION_SCHEDULED` | Theo dõi mốc hết hạn; có quy trình sau restore. |

**Kết luận tại thời điểm bảng trên:** yêu cầu **chưa hoàn tất toàn bộ** trong phạm vi đánh giá, dù một số bản sao đã xóa. Đội vận hành phải theo dõi lỗi và phản hồi trung thực theo quy trình và thời hạn áp dụng.

### Bước 4 — Kiểm tra việc khôi phục dữ liệu

Sau một sự cố vận hành, đội SRE khôi phục hệ thống từ bản sao lưu cũ. Nếu không có danh sách yêu cầu xóa/hạn chế còn hiệu lực và cơ chế đối soát, dữ liệu về Linh có thể xuất hiện trở lại. Phương án khôi phục cần xem xét **quy tắc tái áp trạng thái**, cách ngăn dữ liệu cũ tiếp tục được xử lý trước khi đối soát và trách nhiệm xác nhận sau restore.

Đây là ví dụ điển hình cho thấy **trạng thái quản trị** phải tồn tại như thông tin điều khiển xuyên suốt luồng xử lý, thay vì chỉ là cờ `deleted = true` trong một bảng ứng dụng.

## 13. Theo dõi và phát hiện sai lệch trạng thái

Việc có schema và bảng lịch sử vẫn chưa đủ; cần quan sát được những thay đổi không thành công hoặc không hợp lệ.

| Chỉ số / tín hiệu | Điều cần đo | Hành động khi bất thường |
|---|---|---|
| **Chuyển trạng thái quá hạn** | Số đối tượng/job vượt hạn xử lý được đặt theo chính sách/quy trình. | Xác định hệ thống chậm, ưu tiên xử lý và cập nhật người phụ trách. |
| **Sai lệch desired/observed** | Bản sao vẫn hoạt động trong khi trạng thái mong muốn là hạn chế/xóa. | Chặn xử lý tiếp theo khi phù hợp, đối soát và khắc phục. |
| **Lỗi chuyển trái phép** | Dịch vụ hoặc nhân viên cố chuyển trạng thái không có quyền/không hợp lệ. | Điều tra cấu hình phân quyền, thử truy cập sai, lỗi logic hoặc hành vi lạm dụng. |
| **Sự kiện lặp hoặc lệch phiên bản** | Một yêu cầu bị xử lý nhiều lần hay hai worker ghi xung đột. | Kiểm tra idempotency, version, thứ tự sự kiện và cơ chế retry. |
| **Dữ liệu xuất hiện trở lại** | Bản ghi từng được xác nhận xóa lại có mặt trong hệ thống. | Kiểm tra restore, ETL, cache, đồng bộ và luồng sao chép. |
| **Thay đổi không có lý do/bằng chứng** | Thiếu `reason_code`, phiên bản chính sách, mã quy trình hoặc xác nhận. | Xem lại thiết kế kiểm toán và kiểm soát luồng ghi. |
| **Ngoại lệ lưu giữ không được rà soát** | Legal hold hoặc điều kiện giữ khác kéo dài không có người đánh giá. | Xác định Owner, kiểm tra phạm vi và mốc đánh giá tiếp theo. |

Nên ghi nhận số lượng, trạng thái và thời gian xử lý theo nhóm dữ liệu hoặc hệ thống để giám sát; hạn chế hiển thị định danh của từng cá nhân trong dashboard khi không cần. Bản thân dashboard, cảnh báo và nhật ký giám sát cũng cần phân quyền và chính sách lưu giữ.

### Xử lý khi có sự cố

Nếu phát hiện dữ liệu bị xóa sai, bị phục hồi trái với quyết định trước đó hoặc tiếp tục chia sẻ sau khi đã hạn chế xử lý, cần xác định phạm vi, hệ thống, chủ thể và thời điểm; cô lập luồng khi cần, bảo toàn bằng chứng phù hợp và điều tra nguyên nhân. Đánh giá xem đây có phải sự cố bảo mật hoặc vi phạm dữ liệu cá nhân theo định nghĩa áp dụng, các nghĩa vụ thông báo và bước khắc phục tiếp theo. Không nên tự động xóa nhật ký trước khi đánh giá vì có thể mất bằng chứng cần thiết cho ứng phó sự cố.

## 14. Những lỗi thiết kế thường gặp

1. **Chỉ lưu `deleted = true` trên hồ sơ người dùng.** Không thể biết lý do, phạm vi, ai thực hiện, thời điểm, tình trạng các bản sao và tác vụ thất bại.
2. **Ghi `DELETED` ngay khi nhận yêu cầu.** Trộn trạng thái quy trình với trạng thái dữ liệu, tạo thông báo sai và mất khả năng theo dõi job.
3. **Dùng một `status` chung cho mọi mục đích.** Rút đồng ý tiếp thị có thể vô tình khóa tài khoản đang hoạt động hoặc không chặn bản tin tại nhà cung cấp.
4. **Không theo dõi kho phân tích và file xuất.** Bản gốc được xử lý nhưng bản sao vẫn được dùng và chia sẻ.
5. **Coi `ARCHIVED` là đã xóa.** Dữ liệu lưu trữ vẫn tồn tại và cần giới hạn mục đích, quyền truy cập và thời hạn.
6. **Coi giả danh hay mã hóa là ẩn danh.** Dữ liệu vẫn có thể liên kết hoặc giải mã; cần đánh giá phương tiện tái nhận diện hợp lý.
7. **Không kiểm tra ngoại lệ lưu giữ.** Job tự động xóa nhầm chứng từ có nghĩa vụ lưu hoặc giữ toàn bộ dữ liệu quá lâu chỉ vì một ngoại lệ hẹp.
8. **Ghi cả dữ liệu gốc vào audit log.** Tạo thêm bản sao dữ liệu nhạy cảm, tăng bề mặt rủi ro và độ khó khi xóa.
9. **Không có version hoặc khóa idempotency.** Các worker xử lý trùng, lỗi thứ tự hoặc ghi đè quyết định mới.
10. **Không xử lý restore.** Dữ liệu đã xóa lại xuất hiện sau khôi phục từ backup.
11. **Không có người chịu trách nhiệm cho trạng thái chờ.** Các tác vụ `FAILED_RETRYABLE` hoặc `WAITING_FOR_VENDOR` kéo dài không được xử lý.
12. **Tin tuyệt đối vào phản hồi `200 OK`.** Kết quả API có thể chỉ nghĩa là yêu cầu đã được nhận; phải phân biệt được tiếp nhận, hoàn tất và xác minh theo hợp đồng/hệ thống.

## 15. Checklist triển khai theo Privacy by Design

Khi thiết kế hoặc rà soát luồng thay đổi trạng thái dữ liệu cá nhân, hãy kiểm tra:

- [ ] Đã xác định **đối tượng theo dõi**: nhóm chủ thể, loại bản ghi, mục đích, hệ thống và bản sao?
- [ ] Có mô hình **trạng thái hiện tại** và **lịch sử sự kiện** rõ ràng, tránh nhập nhằng trạng thái yêu cầu với trạng thái dữ liệu?
- [ ] Mỗi chuyển trạng thái có **trigger, điều kiện, quyền thực thi, lý do, phiên bản chính sách và bằng chứng**?
- [ ] Có cách thể hiện **hạn chế xử lý, ngoại lệ lưu giữ, trạng thái đồng ý** theo từng mục đích thay vì một cờ chung?
- [ ] Đã xác định **thời hạn lưu, mốc bắt đầu, điều kiện kết thúc và đầu mối xóa** phù hợp từng loại dữ liệu?
- [ ] Các hệ thống downstream, cache, dữ liệu dẫn xuất, backup và nhà cung cấp có cơ chế **nhận, thực thi và báo trạng thái**?
- [ ] Có kiểm soát **đồng thời, idempotency, retry, đối soát và ngăn tái tạo dữ liệu đã xóa/hạn chế**?
- [ ] Nhật ký chỉ chứa metadata cần thiết, được phân quyền, bảo vệ tính toàn vẹn và có vòng đời lưu giữ riêng?
- [ ] Có quy trình thực hiện quyền của chủ thể dữ liệu, xác minh phạm vi, xử lý ngoại lệ và phản hồi theo quy định?
- [ ] Có chỉ số phát hiện sai lệch, trách nhiệm xử lý lỗi và kiểm tra sau khôi phục hệ thống?
- [ ] Những thay đổi mục đích, công cụ phân tích hoặc bên nhận mới đã được rà soát nguy cơ và nhu cầu **PIA/DPIA** khi phù hợp?

**Ghi nhớ:** Theo dõi trạng thái của dữ liệu là quản lý **một chuỗi quyết định và bằng chứng xuyên hệ thống**, không chỉ cập nhật một cột `status`. Một thiết kế đáng tin cậy phải cho biết dữ liệu liên quan đến **ai**, đang được dùng **cho mục đích nào**, **vì sao** chuyển trạng thái, **ai** thực hiện, **bản sao nào** đã thay đổi và **điều gì còn chờ hoàn tất**. Nhờ vậy tổ chức mới có thể thực thi giảm thiểu thu thập, minh bạch, giới hạn lưu giữ, xóa dữ liệu và quyền của chủ thể dữ liệu một cách có thể kiểm chứng trong toàn bộ vòng đời.
