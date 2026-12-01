# Phân tích thời gian chờ, bước bàn giao và điểm gây lỗi trong quy trình hiện tại

Trong module `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, Internal Developer Platform (IDP) được thiết kế như một sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Để thiết kế đúng sản phẩm đó, đội nền tảng cần hiểu cách lập trình viên đang hoàn thành công việc ngày hôm nay: họ bắt đầu từ đâu, phải chờ ai, chuyển yêu cầu qua những nhóm nào, nhập lại thông tin ở đâu và thường gặp lỗi tại bước nào.

Phân tích quy trình hiện tại giúp biến những nhận xét như “cấp môi trường mất quá lâu” hoặc “phải mở quá nhiều ticket” thành bằng chứng có thể kiểm tra. Kết quả là một bức tranh về hành trình thực tế, trong đó thời gian xử lý, thời gian nằm chờ, các lần bàn giao và các điểm lỗi được ghi nhận riêng. Bức tranh này là cơ sở để xác định năng lực nào nên được đưa vào service catalog, bước nào có thể tự phục vụ, chính sách nào cần hiển thị sớm và khâu nào cần cải thiện trước.

## Vì sao cần phân tích quy trình hiện tại?

Một quy trình cấp phát dịch vụ có thể đi qua nhiều người và hệ thống: lập trình viên điền biểu mẫu, quản lý xác nhận nhu cầu, đội nền tảng kiểm tra, đội mạng hoặc bảo mật phê duyệt, kỹ sư hạ tầng cấp tài nguyên rồi người yêu cầu xác minh kết quả. Mỗi bước riêng lẻ có thể hợp lý, nhưng toàn bộ hành trình vẫn có thể chậm vì các yêu cầu xếp hàng giữa các bước, thông tin không đầy đủ, quyền sở hữu không rõ hoặc trạng thái không được cập nhật.

Nếu chỉ nhìn vào thời gian thực thi của công cụ cấp phát, đội nền tảng có thể kết luận rằng hệ thống hoạt động nhanh trong khi người dùng vẫn phải đợi nhiều ngày để nhận môi trường. Ngược lại, nếu chỉ hỏi người dùng cảm thấy chậm ở đâu, đội nền tảng có thể tập trung vào bước gây khó chịu nhất mà bỏ qua nút thắt có tác động lớn nhất đến tổng thời gian.

Phân tích cần trả lời được những câu hỏi cụ thể:

- Từ lúc người dùng bắt đầu yêu cầu đến khi có thể sử dụng dịch vụ mất bao lâu?
- Bao nhiêu thời gian là công việc thực sự, bao nhiêu thời gian là chờ trong hàng đợi hoặc chờ phản hồi?
- Yêu cầu được chuyển giữa những vai trò, nhóm và hệ thống nào? Mỗi lần chuyển có cần thiết không?
- Những trường hợp nào bị trả lại, phải bổ sung thông tin, gửi lại hoặc thực hiện thủ công?
- Lỗi xuất hiện ở bước nào, do nguyên nhân gì và ảnh hưởng đến bao nhiêu yêu cầu?
- Người dùng có biết ai đang xử lý, trạng thái hiện tại là gì và họ cần làm gì tiếp theo không?

Phạm vi nên được giới hạn theo một hành trình có kết quả rõ ràng, chẳng hạn “tạo một dịch vụ nội bộ có compute, network và storage trong môi trường thử nghiệm”. Khi đã hiểu hành trình này, đội nền tảng có thể mở rộng phân tích sang production, thay đổi quy mô, cấp quyền, khôi phục hoặc thu hồi tài nguyên.

## Phân biệt thời gian xử lý và thời gian chờ

Để phân tích có ý nghĩa, cần thống nhất các khái niệm trước khi thu thập dữ liệu.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Lead time | Thời gian trôi qua từ khi yêu cầu được gửi hoặc bắt đầu đến khi kết quả được chấp nhận | Từ lúc tạo yêu cầu cấp môi trường đến lúc dịch vụ sẵn sàng và được xác minh |
| Touch time | Tổng thời gian một người hoặc hệ thống thực sự làm việc trên yêu cầu | Kiểm tra biểu mẫu, xem xét quyền, chạy provisioning, xác minh endpoint |
| Queue time | Thời gian yêu cầu nằm chờ trước khi được xử lý ở bước tiếp theo | Chờ quản lý phê duyệt hoặc chờ kỹ sư mạng nhận ticket |
| Blocked time | Thời gian công việc bị chặn vì thiếu thông tin, quyền, phụ thuộc hoặc điều kiện cần thiết | Chờ người yêu cầu bổ sung owner hoặc chờ quota được cấp |
| Handoff | Việc chuyển trách nhiệm hoặc quyền xử lý từ một vai trò, nhóm hay hệ thống sang nơi khác | Đội nền tảng chuyển yêu cầu mở cổng mạng cho đội bảo mật |
| Rework | Công việc phải làm lại vì kết quả trước đó thiếu, sai hoặc không đáp ứng điều kiện | Ticket bị trả lại vì thiếu phân loại dữ liệu hoặc sai môi trường |

Lead time là khoảng thời gian người dùng cảm nhận. Touch time cho biết lượng công sức trực tiếp. Queue time và blocked time giải thích phần thời gian bị mất giữa các thao tác. Cần tránh cộng trùng: một khoảng chờ có thể đồng thời được gắn nhãn “queue” và “blocked” để phân tích nguyên nhân, nhưng chỉ được tính một lần trong tổng thời gian chờ.

Thời gian nên được đo theo cùng một quy ước. Nếu dùng giờ lịch, phải tính cả buổi tối, cuối tuần và ngày nghỉ. Nếu dùng giờ làm việc, cần ghi rõ lịch làm việc, múi giờ và cách xử lý khoảng thời gian ngoài giờ. Có thể báo cáo cả hai: lead time theo giờ lịch phản ánh thời gian người dùng phải đợi; thời gian trong giờ hỗ trợ giúp đánh giá năng lực xử lý của các nhóm. Không nên so sánh số liệu dùng hai quy ước khác nhau.

Một cách tính cơ bản:

\[
\text{Lead time} = \text{Thời điểm hoàn tất} - \text{Thời điểm bắt đầu}
\]

\[
\text{Touch time} = \sum \text{Thời lượng xử lý chủ động của các bước}
\]

\[
\text{Wait time} = \text{Lead time} - \text{Touch time}
\]

\[
\text{Tỷ lệ thời gian chờ} = \frac{\text{Wait time}}{\text{Lead time}} \times 100\%
\]

Các công thức này giả định các khoảng thời gian trong hành trình được ghi nhận đầy đủ và không chồng lấn. Nếu nhiều nhóm xử lý song song, cần mô hình hóa nhánh song song và đường găng; không cộng thời lượng của các nhánh như thể chúng diễn ra nối tiếp.

## Vẽ lại hành trình đang diễn ra

Đội nền tảng nên mô tả **quy trình thực tế đang diễn ra** (as-is), bao gồm cả cách làm ngoài tài liệu chính thức. Một sơ đồ quy trình được công bố có thể nói rằng yêu cầu đi thẳng từ portal đến provisioning, trong khi thực tế kỹ sư vẫn phải gửi tin nhắn để tìm người phê duyệt, tạo ticket phụ hoặc nhập lại thông tin vào bảng tính. Những bước không chính thức này thường là nơi xuất hiện chờ đợi và lỗi.

Một cách làm hữu ích là lập bản đồ theo vai trò (swimlane):

| Vai trò hoặc hệ thống | Những việc cần ghi nhận |
| --- | --- |
| Lập trình viên hoặc nhóm yêu cầu | Tìm hướng dẫn, chọn template, điền thông tin, bổ sung dữ liệu, kiểm tra kết quả |
| Quản lý hoặc chủ sở hữu dịch vụ | Xác nhận mục đích, owner, môi trường, ngân sách hoặc mức độ ưu tiên |
| Service catalog và cổng self-service | Thu nhận yêu cầu, xác thực trường dữ liệu, tạo mã yêu cầu, hiển thị trạng thái |
| Đội nền tảng | Phân loại, kiểm tra hợp đồng, điều phối, cấp compute và theo dõi trạng thái |
| Đội mạng và bảo mật | Xem xét phạm vi kết nối, rule, chứng chỉ, phân loại dữ liệu và ngoại lệ |
| Hệ thống hạ tầng | Thực thi provisioning, trả kết quả, phát sinh lỗi hoặc trạng thái một phần |
| Đội vận hành hoặc hỗ trợ | Xử lý sự cố, thay đổi, bàn giao hướng dẫn và tiếp nhận yêu cầu sau cấp phát |

Không phải hành trình nào cũng cần tất cả vai trò. Bản đồ chỉ nên chứa các vai trò thực sự tham gia vào loại yêu cầu đang nghiên cứu. Với mỗi bước, ghi lại người chịu trách nhiệm, đầu vào, đầu ra, điều kiện bắt đầu, điều kiện hoàn tất, hệ thống được dùng và nơi lưu bằng chứng.

```mermaid
flowchart TD
    A[Developer tạo yêu cầu] --> B{Thông tin đầy đủ?}
    B -- Không --> C[Trả yêu cầu để bổ sung]
    C --> A
    B -- Có --> D[Quản lý xác nhận owner và nhu cầu]
    D --> E[Đội nền tảng kiểm tra hợp đồng và quota]
    E --> F{Cần phê duyệt mạng hoặc bảo mật?}
    F -- Có --> G[Đội chuyên trách xem xét]
    G --> H{Được chấp thuận?}
    H -- Không --> I[Điều chỉnh hoặc từ chối có lý do]
    I --> A
    H -- Có --> J[Orchestrator cấp phát tài nguyên]
    F -- Không --> J
    J --> K{Tài nguyên sẵn sàng?}
    K -- Không --> L[Điều tra lỗi và xử lý provisioning]
    L --> J
    K -- Có --> M[Developer xác minh và sử dụng]
    M --> N[Đóng yêu cầu và ghi nhận kết quả]
```

Sơ đồ trên chỉ là khung để bắt đầu phỏng vấn và đối chiếu dữ liệu. Khi khảo sát, hãy bổ sung các bước thực tế như trao đổi qua chat, chờ lịch họp, nhập lại thông tin, xin ngoại lệ hoặc xử lý thủ công. Cũng cần ghi nhận những nhánh xảy ra không thường xuyên nhưng gây hậu quả lớn, ví dụ yêu cầu bị từ chối vì vi phạm chính sách hoặc cấp phát thành công một phần.

## Cách thu thập bằng chứng

Không nên xây dựng bản đồ chỉ từ trí nhớ của một nhóm. Hãy kết hợp nhiều nguồn để đối chiếu lời kể với sự kiện thực tế.

**Phỏng vấn người thực hiện công việc.** Trao đổi với lập trình viên, người phê duyệt, đội nền tảng, mạng, bảo mật và vận hành. Yêu cầu họ mô tả một yêu cầu gần đây từ lúc bắt đầu đến khi hoàn tất. Hỏi điều gì khiến yêu cầu phải dừng, họ biết phải chuyển cho ai bằng cách nào và thông tin nào thường bị thiếu. Câu hỏi về một trường hợp cụ thể thường cho dữ liệu tốt hơn câu hỏi chung như “quy trình có chậm không?”.

**Quan sát trực tiếp.** Theo dõi một người dùng thực hiện yêu cầu qua portal, ticket, chat, CLI và các công cụ khác. Ghi lại số lần chuyển cửa sổ, nhập lại trường dữ liệu, tìm tài liệu và hỏi người khác. Quan sát giúp phát hiện thao tác không xuất hiện trong ticket hoặc sơ đồ quy trình.

**Phân tích lịch sử yêu cầu.** Lấy mẫu ticket, request ID, sự kiện của portal, pipeline, log controller và thông báo lỗi. Tìm dấu thời gian tạo, nhận, bắt đầu xử lý, chuyển nhóm, chờ phê duyệt, retry, hoàn tất và đóng. Nếu một bước diễn ra ngoài hệ thống, ghi rõ dữ liệu không quan sát được thay vì giả định rằng không có thời gian chờ.

**Đối chiếu với tài liệu hiện có.** So sánh quy trình được mô tả trong hướng dẫn với các bước thực tế. Khác biệt giữa “quy trình chuẩn” và “cách mọi người phải làm để hoàn thành việc” là một phát hiện cần điều tra.

**Lấy mẫu đủ đa dạng.** Phân nhóm theo loại yêu cầu, môi trường, nhóm phát triển, độ phức tạp, vùng triển khai và việc có cần phê duyệt đặc biệt hay không. Không gộp yêu cầu tạo database production với yêu cầu tạo môi trường thử nghiệm đơn giản rồi dùng một con số trung bình để đại diện cho cả hai.

Khi thu thập dữ liệu, chỉ giữ thông tin cần cho phân tích. Có thể dùng mã yêu cầu đã ẩn danh và tên vai trò thay cho tên cá nhân. Không đưa token, secret, dữ liệu khách hàng hoặc nội dung nhạy cảm vào bản đồ quy trình hay báo cáo.

## Mô hình sự kiện tối thiểu

Để tính thời gian chờ và tìm điểm bàn giao, mỗi yêu cầu nên có một định danh xuyên suốt các hệ thống. Một bản ghi sự kiện có thể chứa:

| Trường | Mục đích |
| --- | --- |
| `request_id` | Liên kết các sự kiện của cùng một yêu cầu |
| `event_time` | Thời điểm sự kiện xảy ra, có múi giờ rõ ràng |
| `stage` | Bước trong hành trình, ví dụ `intake`, `approval`, `provisioning` |
| `event_type` | Tạo, nhận, bắt đầu, chuyển giao, bị chặn, retry, hoàn tất hoặc hủy |
| `owner_role` | Vai trò hoặc nhóm đang chịu trách nhiệm |
| `status` | Trạng thái sau sự kiện |
| `reason_code` | Lý do chờ, trả lại, từ chối hoặc thất bại theo danh mục thống nhất |
| `request_type` | Loại năng lực: compute, network, storage hoặc môi trường dịch vụ |
| `environment` | Môi trường như development, staging hoặc production |
| `attempt` | Số lần thử thực thi hoặc cấp phát |

Ví dụ một chuỗi sự kiện rút gọn:

```yaml
requestId: req-2048
events:
  - time: "2026-04-14T09:00:00+07:00"
    stage: intake
    type: submitted
    ownerRole: developer
  - time: "2026-04-14T09:10:00+07:00"
    stage: intake
    type: accepted
    ownerRole: platform-intake
  - time: "2026-04-14T13:00:00+07:00"
    stage: manager-approval
    type: approved
    ownerRole: service-owner
  - time: "2026-04-14T13:05:00+07:00"
    stage: platform-review
    type: started
    ownerRole: platform-team
```

Đây là dữ liệu minh họa. Trong hệ thống thật, thời gian cần được ghi tự động tại thời điểm chuyển trạng thái; không nên nhập lại thủ công sau khi công việc đã xong. Cần định nghĩa rõ sự kiện nào đánh dấu “đã nhận”, “bắt đầu xử lý”, “bị chặn” và “hoàn tất”. Nếu các nhóm dùng ý nghĩa khác nhau cho cùng một trạng thái, số liệu tổng hợp sẽ không đáng tin cậy.

Một request ID chung cũng giúp phân biệt thời gian nằm trong hàng đợi của ticket với thời gian chạy thực tế của công cụ provisioning. Khi một yêu cầu được tách thành nhiều ticket con, các ticket con cần liên kết với yêu cầu cha để có thể tái dựng toàn bộ hành trình.

## Ví dụ phân tích một yêu cầu cấp môi trường

Giả sử một nhóm phát triển yêu cầu môi trường cho dịch vụ nội bộ, gồm compute, kết nối mạng nội bộ và một volume lưu trữ. Bảng dưới đây là **tình huống giả định để minh họa cách tính**, không phải số liệu đo được của tổ chức.

| Bước | Vai trò thực hiện | Thời gian xử lý | Thời gian chờ trước bước | Bàn giao hoặc vấn đề |
| --- | --- | ---: | ---: | --- |
| Gửi và kiểm tra yêu cầu | Developer, intake | 10 phút | 0 | Yêu cầu được tiếp nhận |
| Xác nhận owner và nhu cầu | Quản lý dịch vụ | 5 phút | 3 giờ 50 phút | Yêu cầu chờ người có quyền xác nhận |
| Rà soát hợp đồng và quota | Đội nền tảng | 30 phút | 0 | Kiểm tra đầu vào và giới hạn |
| Phê duyệt mạng/bảo mật | Đội chuyên trách | 10 phút | 20 giờ 15 phút | Chuyển ticket sang nhóm khác, chờ xử lý qua đêm |
| Cấp phát compute, network, storage | Orchestrator và đội nền tảng | 2 giờ | 0 | Thực thi và xác minh tài nguyên |
| Xác minh kết quả | Developer | 15 phút | 3 giờ | Người yêu cầu nhận thông báo rồi mới kiểm tra |

Tổng thời gian từ lúc gửi đến khi đóng yêu cầu là **30 giờ 15 phút**. Tổng thời gian xử lý chủ động là **3 giờ 10 phút**. Tổng thời gian chờ là **27 giờ 05 phút**, tương đương khoảng **89,5% lead time**. Trong ví dụ này, việc tăng tốc riêng lệnh provisioning khó cải thiện đáng kể trải nghiệm nếu thời gian chờ phê duyệt và xác minh vẫn giữ nguyên.

Hành trình có sáu lần chuyển trách nhiệm chính: developer sang quản lý, quản lý sang nền tảng, nền tảng sang nhóm mạng/bảo mật, nhóm chuyên trách trả lại nền tảng, nền tảng chuyển kết quả cho developer và developer xác nhận lại với nền tảng. Mỗi lần bàn giao có thể tạo ra thời gian chờ, mất ngữ cảnh hoặc nguy cơ yêu cầu bị bỏ quên.

Từ dữ liệu giả định này, có thể hình thành các giả thuyết cần kiểm chứng:

1. Người yêu cầu không biết trước ai là người phê duyệt hoặc người phê duyệt không có cơ chế thông báo và xử lý theo hàng đợi.
2. Điều kiện mạng/bảo mật chỉ được xem xét sau khi đội nền tảng đã nhận yêu cầu, khiến một phụ thuộc quan trọng xuất hiện muộn.
3. Người dùng không có tín hiệu đủ rõ rằng tài nguyên đã sẵn sàng hoặc không có tiêu chí xác minh được chuẩn hóa.
4. Hệ thống chưa thể hiện thời gian chờ theo từng nhóm nên khó xác định nơi cần cải thiện.

Đây mới là giả thuyết. Cần đối chiếu với nhiều yêu cầu thực tế và trao đổi với các vai trò liên quan trước khi kết luận nguyên nhân gốc.

## Phân loại điểm bàn giao

Một lần bàn giao là thời điểm trách nhiệm xử lý chuyển từ người hoặc nhóm này sang người hoặc nhóm khác. Bàn giao có thể cần thiết, ví dụ quyết định ngoại lệ production cần người có thẩm quyền phê duyệt. Vấn đề xuất hiện khi bàn giao không rõ người nhận, không có tiêu chí hoàn tất, thiếu dữ liệu hoặc tạo ra hàng đợi không nhìn thấy.

Có thể phân loại bàn giao theo các dạng sau:

- **Bàn giao trách nhiệm:** một nhóm chuyển ticket cho nhóm khác nhưng không xác nhận người nhận hoặc thời hạn xử lý.
- **Bàn giao phê duyệt:** yêu cầu chờ quyết định từ chủ sở hữu, quản lý, bảo mật, mạng hoặc tài chính.
- **Bàn giao dữ liệu:** người dùng phải nhập lại cùng một thông tin vào nhiều biểu mẫu hoặc hệ thống.
- **Bàn giao công cụ:** một phần quy trình diễn ra trong portal, phần khác trong ticket, chat, bảng tính hoặc CLI mà không có liên kết trạng thái.
- **Bàn giao kết quả:** đội kỹ thuật hoàn tất nhưng người dùng không nhận được endpoint, hướng dẫn hoặc tiêu chí xác minh rõ ràng.
- **Bàn giao vận hành:** tài nguyên được tạo nhưng không có owner chịu trách nhiệm theo dõi, backup, gia hạn và thu hồi.

Với mỗi lần bàn giao, hãy ghi lại người gửi, người nhận, dữ liệu đi kèm, điều kiện chấp nhận, thời điểm chuyển, thời điểm được nhận và thời điểm xử lý bắt đầu. Khoảng cách giữa “đã chuyển” và “đã nhận” cho biết thời gian yêu cầu có thể nằm ngoài tầm nhìn của cả hai nhóm.

Một bảng bàn giao nên có thêm câu hỏi: bước này có tạo ra quyết định hoặc kiểm soát cần thiết không? Nếu có, có thể đưa quy tắc vào biểu mẫu hoặc policy engine để kiểm tra sớm hơn không? Nếu không, có thể bỏ lần chuyển trách nhiệm hoặc để một hệ thống điều phối tự thực hiện không?

## Phân loại điểm gây lỗi và làm lại

Không phải mọi yêu cầu chậm đều do một người xử lý chậm. Lỗi thường phát sinh từ hợp đồng không rõ, phụ thuộc bị phát hiện muộn, quyền không đúng, dữ liệu thiếu hoặc trạng thái giữa các hệ thống không đồng bộ. Nên phân loại theo nơi lỗi bắt đầu và tác động của nó.

| Nhóm lỗi | Dấu hiệu quan sát | Ví dụ trong quy trình IDP |
| --- | --- | --- |
| Khám phá và hướng dẫn | Người dùng không tìm thấy năng lực hoặc chọn sai loại yêu cầu | Không biết chọn template nào để tạo service mới |
| Chất lượng đầu vào | Yêu cầu bị trả lại hoặc phải bổ sung nhiều lần | Thiếu owner, môi trường, phân loại dữ liệu hoặc thông số dung lượng |
| Danh tính và quyền | Không thể tạo hoặc thay đổi tài nguyên | Nhóm chưa được gán quyền vào project hoặc namespace |
| Chính sách và phê duyệt | Yêu cầu bị chặn hoặc phải xin ngoại lệ | Endpoint public cần xem xét bổ sung nhưng điều kiện không được công bố |
| Phụ thuộc và năng lực | Một bước phải chờ tài nguyên hoặc nhóm khác | Hết quota, thiếu địa chỉ IP hoặc vùng không có capacity |
| Thực thi hạ tầng | Provisioning thất bại, timeout hoặc chỉ thành công một phần | Compute đã tạo nhưng volume chưa được gắn |
| Tích hợp và trạng thái | Các hệ thống hiển thị trạng thái khác nhau | Portal báo `Ready` trong khi endpoint chưa phân giải DNS |
| Bàn giao và vận hành | Không rõ ai tiếp tục hoặc ai sở hữu sau khi tạo | Không có owner nhận cảnh báo hoặc gia hạn tài nguyên |

Với mỗi lỗi, ghi nhận mã nguyên nhân, bước phát hiện, bước thực sự gây ra lỗi, số lần thử lại, thời gian phục hồi và mức ảnh hưởng đến người dùng. Phân biệt lỗi được phát hiện tại một bước với nguyên nhân bắt đầu ở bước trước đó. Ví dụ, provisioning báo lỗi do thiếu quyền nhưng nguyên nhân gốc có thể là bước intake không thu thập đúng project hoặc service account.

Một số kỹ thuật hỗ trợ tìm nguyên nhân gồm phân tích Pareto để tìm nhóm lỗi chiếm tỷ trọng lớn, phương pháp “5 Why” để lần theo chuỗi nguyên nhân và sơ đồ xương cá để xem xét nhóm yếu tố con người, quy trình, công cụ, dữ liệu và chính sách. Những kỹ thuật này nên dựa trên sự kiện và phỏng vấn, không dùng để quy lỗi cho cá nhân.

## Các chỉ số nên theo dõi

Một bảng điều khiển hữu ích cần thể hiện cả thời gian, chất lượng và độ ổn định của hành trình. Không nên chỉ dùng một chỉ số tổng hợp.

| Chỉ số | Cách đo | Câu hỏi được trả lời |
| --- | --- | --- |
| Lead time P50/P75/P90 | Phân vị thời gian từ gửi yêu cầu đến hoàn tất | Phần lớn người dùng phải chờ bao lâu và các trường hợp chậm kéo dài đến mức nào? |
| Touch time | Tổng thời gian xử lý chủ động | Có bao nhiêu công sức trực tiếp trong hành trình? |
| Queue time theo bước | Thời gian chờ ở từng hàng đợi | Yêu cầu thường nằm chờ ở đâu? |
| Wait-time ratio | Thời gian chờ chia cho lead time | Bao nhiêu phần trăm hành trình là chờ? |
| Handoff count | Số lần trách nhiệm chuyển nhóm hoặc vai trò | Quy trình có quá nhiều điểm chuyển giao không? |
| First-pass yield | Tỷ lệ yêu cầu hoàn tất mà không bị trả lại hoặc sửa đầu vào | Hợp đồng và hướng dẫn có đủ rõ ngay lần đầu không? |
| Rework rate | Tỷ lệ yêu cầu có ít nhất một lần làm lại | Bao nhiêu yêu cầu phải xử lý lặp? |
| Failure rate theo bước | Tỷ lệ yêu cầu thất bại tại từng giai đoạn | Điểm nào có nguy cơ thất bại cao nhất? |
| Manual intervention rate | Tỷ lệ yêu cầu cần người can thiệp ngoài luồng chuẩn | Năng lực self-service đã bao phủ được bao nhiêu trường hợp? |
| Abandonment rate | Tỷ lệ yêu cầu bị bỏ dở hoặc không được hoàn tất | Người dùng có từ bỏ vì quy trình quá khó hoặc quá lâu không? |
| Backlog age và WIP | Tuổi của yêu cầu đang chờ và số yêu cầu đang xử lý | Hàng đợi có tăng và nhóm có đang nhận quá nhiều việc cùng lúc không? |

Nên xem P50 cùng P90. Trung vị cho biết trải nghiệm điển hình; P90 giúp nhận ra những trường hợp hiếm nhưng rất chậm. Trung bình có thể bị kéo lệch bởi một số yêu cầu kéo dài. Các chỉ số cũng cần phân đoạn theo loại tài nguyên, môi trường, nhóm, độ phức tạp và có/không có phê duyệt đặc biệt.

Định nghĩa mẫu số phải nhất quán. Ví dụ, first-pass yield cần nói rõ yêu cầu bị trả lại vì thiếu thông tin có được tính là thất bại hay không; abandonment rate cần quy định khoảng thời gian nào không có hoạt động thì được coi là bỏ dở. Khi thay đổi định nghĩa, phải ghi lại phiên bản để không so sánh sai dữ liệu trước và sau.

## Từ phát hiện đến nguyên nhân gốc

Khi một bước có queue time lớn hoặc tỷ lệ lỗi cao, đừng mặc định rằng cần tự động hóa ngay bước đó. Trước tiên hãy tìm hiểu vì sao hàng đợi tồn tại và quyết định nào đang được thực hiện.

Ví dụ, nếu phê duyệt mạng chiếm nhiều thời gian, có thể có nhiều nguyên nhân khác nhau:

- Người phê duyệt phải đọc lại thông tin đã có ở portal vì ticket không mang theo dữ liệu.
- Yêu cầu mạng không phân loại được mức rủi ro nên mọi trường hợp đều vào cùng một hàng đợi.
- Chính sách chưa được mô tả thành quy tắc nên người xử lý phải hỏi chuyên gia.
- Không có người thay thế khi người phê duyệt vắng mặt.
- Nhiều yêu cầu được gom xử lý theo đợt dù một số trường hợp có thể kiểm tra tự động.

Mỗi nguyên nhân dẫn đến hướng cải thiện khác nhau. Có thể chuẩn hóa dữ liệu đầu vào, hiển thị điều kiện truy cập trong catalog, kiểm tra policy tự động, phân luồng theo rủi ro hoặc làm rõ cơ chế ủy quyền. Với quyết định cần chuyên gia, mục tiêu có thể là rút ngắn thời gian nhận và xử lý, không phải bỏ kiểm soát.

Một cách ưu tiên phát hiện là xem xét đồng thời bốn yếu tố: tổng thời gian bị ảnh hưởng, số lượng yêu cầu gặp vấn đề, mức độ nghiêm trọng đối với người dùng và khả năng thay đổi trong phạm vi đội nền tảng. Một bước chậm 20 giờ nhưng chỉ xuất hiện ở một trường hợp ngoại lệ có thể có ưu tiên thấp hơn một lỗi 30 phút xảy ra ở hầu hết yêu cầu.

## Liên hệ phát hiện với thiết kế Internal Developer Platform

Kết quả phân tích cần chuyển thành quyết định sản phẩm cụ thể. Bản đồ hành trình và số liệu chỉ có giá trị khi giúp xác định năng lực nào sẽ cải thiện trải nghiệm của lập trình viên.

| Phát hiện trong quy trình hiện tại | Hướng thiết kế IDP có thể xem xét |
| --- | --- |
| Người dùng không biết bắt đầu từ đâu | Service catalog có phân loại theo công việc và hướng dẫn chọn năng lực |
| Biểu mẫu yêu cầu nhiều trường khó hiểu | Template theo loại dịch vụ, có ví dụ, mặc định và kiểm tra đầu vào |
| Cùng thông tin phải nhập vào nhiều nơi | Một hợp đồng/API làm nguồn dữ liệu chung và truyền request ID qua các hệ thống |
| Điều kiện bảo mật chỉ được phát hiện ở cuối quy trình | Policy-as-code và phản hồi điều kiện ngay khi người dùng gửi yêu cầu |
| Yêu cầu chờ vì không rõ quota hoặc vùng hỗ trợ | Catalog công bố năng lực, giới hạn và quota có thể tra cứu |
| Nhiều bước provisioning được điều phối thủ công | Orchestrator theo dõi trạng thái và quản lý phụ thuộc giữa compute, network, storage |
| Người dùng không biết yêu cầu đang ở đâu | Trang trạng thái, thông báo sự kiện, owner hiện tại và lý do bị chặn |
| Tài nguyên tạo xong nhưng thiếu hướng dẫn | Kết quả self-service trả endpoint, thông tin kết nối an toàn và bước tiếp theo |
| Không có người quản lý tài nguyên sau khi tạo | Metadata owner, lifecycle policy, nhắc gia hạn và quy trình thu hồi |

Không phải mọi bước đều nên được loại bỏ. Một phê duyệt có thể là kiểm soát cần thiết đối với production hoặc dữ liệu nhạy cảm. IDP nên đưa kiểm soát đó vào đúng thời điểm, giải thích lý do, thu thập đủ thông tin và chuyển đến người có thẩm quyền với ngữ cảnh đầy đủ. Các trường hợp tiêu chuẩn có thể được kiểm tra tự động theo chính sách đã được phê duyệt; trường hợp ngoại lệ tiếp tục đi qua quy trình xem xét phù hợp.

Nên ưu tiên cải thiện toàn bộ hành trình thay vì tối ưu riêng từng nhóm. Ví dụ, nếu đội nền tảng giảm thời gian provisioning từ hai giờ xuống mười phút nhưng yêu cầu vẫn chờ hai ngày ở bước phê duyệt, người dùng hầu như không nhận thấy khác biệt. Chỉ số thành công phải gắn với kết quả cuối cùng mà developer cần, như thời gian từ yêu cầu đến khi dịch vụ có thể sử dụng an toàn.

## Tránh những kết luận sai khi đọc dữ liệu

Một số sai lầm thường làm bản phân tích thiếu chính xác:

- **Chỉ đo thời gian của hệ thống:** log provisioning không thể hiện thời gian chờ trong chat, email, phê duyệt hoặc ticket phụ.
- **Dùng trung bình cho mọi loại yêu cầu:** yêu cầu thử nghiệm đơn giản và yêu cầu production phức tạp có phân bố thời gian rất khác nhau.
- **Coi mọi thời gian chờ là lãng phí:** một số khoảng chờ là kiểm soát rủi ro có chủ đích; cần đánh giá giá trị và cách tổ chức của chúng.
- **Đếm số ticket thay cho số lần bàn giao:** một ticket có thể đổi nhiều owner, còn một lần bàn giao có thể tạo ticket mới. Cần định nghĩa theo thay đổi trách nhiệm thực tế.
- **Cộng thời gian các nhóm xử lý song song:** cách tính này có thể lớn hơn thời gian người dùng thực sự chờ; phải xác định đường găng.
- **Bỏ qua yêu cầu chưa hoàn tất:** chỉ tính yêu cầu đã đóng sẽ làm số liệu có vẻ tốt hơn vì những trường hợp đang mắc kẹt bị loại khỏi mẫu.
- **Không ghi nhận lần thử lại:** chỉ xem trạng thái cuối cùng có thể che khuất các lỗi và thao tác phục hồi trước đó.
- **Quy lỗi cho cá nhân:** thời gian chờ thường do thiết kế hàng đợi, thiếu dữ liệu, quyền hạn hoặc hệ thống; báo cáo nên tập trung vào cơ chế và điều kiện.
- **Tự động hóa trước khi hiểu nguyên nhân:** tự động hóa một bước không cần thiết hoặc một quy tắc chưa rõ có thể làm lỗi lan nhanh hơn.

Khi dữ liệu thiếu, hãy công bố giới hạn. Ví dụ, nếu không có timestamp lúc một nhóm thực sự bắt đầu xử lý, chỉ có thể đo khoảng thời gian ticket nằm ở nhóm đó; chưa thể tách chính xác touch time khỏi queue time. Ghi rõ điều này giúp nhóm xác định cần bổ sung sự kiện nào trong nền tảng.

## Quy trình thực hiện một đợt phân tích

Một đợt phân tích có thể triển khai theo trình tự sau:

1. **Chọn hành trình và kết quả:** xác định loại yêu cầu, persona, môi trường và điểm kết thúc có thể quan sát, ví dụ dịch vụ đã có endpoint nội bộ và vượt qua kiểm tra sẵn sàng.
2. **Chọn mẫu yêu cầu:** lấy các trường hợp thành công, thất bại, bị trả lại, đang chờ và có ngoại lệ; phân nhóm để tránh trộn các loại yêu cầu khác nhau.
3. **Thu thập dấu thời gian và sự kiện:** nối dữ liệu portal, ticket, approval, pipeline và controller bằng request ID; ghi rõ phần không có dữ liệu.
4. **Phỏng vấn và quan sát:** tái dựng các bước không được ghi log và xác minh ai chịu trách nhiệm ở mỗi thời điểm.
5. **Vẽ bản đồ as-is:** thể hiện vai trò, hệ thống, đầu vào/đầu ra, hàng đợi, bàn giao, vòng lặp và nhánh lỗi.
6. **Tính baseline:** tính lead time, touch time, queue time, phân vị, handoff, rework và failure rate theo từng loại yêu cầu.
7. **Kiểm chứng nguyên nhân:** đối chiếu số liệu với người thực hiện, tìm nguyên nhân gốc và phân biệt vấn đề phổ biến với ngoại lệ.
8. **Xếp thứ tự cơ hội cải thiện:** đánh giá tác động đến developer, tần suất, mức rủi ro, chi phí và khả năng thực hiện.
9. **Định nghĩa phép đo sau thay đổi:** thống nhất chỉ số, mẫu số và nguồn dữ liệu để biết thay đổi có cải thiện hành trình thật hay không.

Đầu ra nên gồm bản đồ quy trình hiện tại, bảng thời gian theo bước, danh sách điểm bàn giao, danh mục lỗi có nguyên nhân, baseline chỉ số và các giả thuyết cải thiện đã được kiểm chứng ở mức phù hợp. Đây là đầu vào cho việc thiết kế service catalog, template, self-service API, policy và cơ chế vận hành của IDP.

## Kết luận

Phân tích thời gian chờ, bước bàn giao và điểm gây lỗi giúp đội nền tảng hiểu chi phí thực sự mà quy trình hiện tại áp lên lập trình viên. Lead time cho thấy người dùng phải đợi bao lâu; touch time và queue time giải thích thời gian đó được sử dụng ở đâu; bản đồ bàn giao cho thấy trách nhiệm và ngữ cảnh di chuyển thế nào; dữ liệu lỗi và rework chỉ ra những điều kiện khiến yêu cầu bị trả lại hoặc thất bại.

Khi kết hợp dấu thời gian từ hệ thống với phỏng vấn và quan sát thực tế, đội IDP có thể xác định đúng nút thắt, giữ lại những kiểm soát cần thiết và thiết kế các năng lực self-service có tác động rõ ràng. Mục tiêu là giúp developer hoàn thành công việc nhanh hơn, biết yêu cầu đang ở đâu, hiểu điều kiện cần đáp ứng và nhận được tài nguyên có thể sử dụng an toàn với ít thao tác thủ công hơn.
