# Xác định các hành trình quan trọng cần đo độ sẵn sàng và thời gian đáp ứng

Internal Developer Platform (IDP) là sản phẩm nội bộ giúp lập trình viên tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Độ tin cậy của nền tảng không chỉ được thể hiện bằng việc portal mở được hay API trả HTTP 200. Điều người dùng cần là hoàn thành công việc: tìm đúng template, tạo repository, cấp database, triển khai phiên bản mới, lấy secret được phép hoặc khôi phục dịch vụ khi có sự cố.

Vì vậy, khi xây dựng chương trình đo độ tin cậy nền tảng, cần bắt đầu từ **hành trình người dùng (user journey)** và kết quả mà hành trình phải tạo ra. Mỗi hành trình gồm nhiều bước, có thể đi qua portal, API, workflow engine, hệ thống danh tính, cloud provider và runtime. Một thành phần riêng lẻ có thể khỏe trong khi hành trình vẫn thất bại; ngược lại, một thành phần có thể suy giảm nhưng người dùng vẫn hoàn thành công việc nhờ retry hoặc cơ chế dự phòng.

Đo độ sẵn sàng và thời gian đáp ứng theo hành trình giúp nhóm nền tảng trả lời hai câu hỏi gần với trải nghiệm thực tế: người dùng có hoàn thành được công việc quan trọng khi cần không, và họ phải chờ bao lâu để hoàn tất công việc đó?

## 1. Phân biệt hành trình người dùng với endpoint và thành phần kỹ thuật

Endpoint là một điểm giao tiếp như `GET /catalog` hoặc `POST /services`. Thành phần kỹ thuật là một hệ thống như API gateway, database, queue hoặc Kubernetes controller. Hành trình người dùng là chuỗi thao tác có mục tiêu bắt đầu từ nhu cầu và kết thúc khi người dùng nhận được kết quả có thể sử dụng.

Ví dụ, endpoint `POST /services` có thể trả `202 Accepted` trong vài mili giây. Nhưng nếu workflow tạo repository, provision database và thiết lập pipeline mất 20 phút hoặc thất bại ở bước cuối, lập trình viên vẫn chưa có dịch vụ sẵn sàng để phát triển. Đo riêng latency của endpoint sẽ không phản ánh thời gian hoàn tất hành trình.

| Đối tượng đo | Ví dụ | Câu hỏi được trả lời |
|---|---|---|
| Endpoint | Latency của `POST /services` | API phản hồi nhanh đến đâu? |
| Component | Availability của workflow engine | Một thành phần có đang hoạt động không? |
| Operation | Thời gian một lần provision database | Một thao tác cụ thể mất bao lâu? |
| User journey | Từ chọn template đến khi service được tạo và có thể deploy | Người dùng có hoàn thành công việc đầu-cuối không? |

Các lớp đo này bổ sung cho nhau. Journey SLI cho biết kết quả người dùng; operation và component metrics giúp giải thích nguyên nhân khi hành trình suy giảm.

## 2. Bắt đầu bằng persona và công việc cần hoàn thành

IDP có nhiều nhóm người dùng. Mỗi nhóm thực hiện những công việc khác nhau và có kỳ vọng độ tin cậy khác nhau.

| Persona | Công việc thường gặp | Kết quả mong đợi |
|---|---|---|
| Developer | Tìm template, tạo service, lấy hướng dẫn và chạy môi trường phát triển | Có thể bắt đầu viết và kiểm thử code mà không cần ticket thủ công |
| Service owner | Cấp tài nguyên, cấu hình runtime, quản lý release và quyền truy cập | Dịch vụ được vận hành trong giới hạn và policy đã công bố |
| On-call engineer | Xem tình trạng, điều tra và thực hiện hành động phục hồi | Khôi phục dịch vụ nhanh, có đủ dữ liệu để quyết định |
| Platform engineer | Cập nhật template, policy, runtime profile và dịch vụ dùng chung | Nền tảng thay đổi an toàn, có thể kiểm soát ảnh hưởng đến tenant |
| Security approver | Xem xét yêu cầu đặc quyền hoặc ngoại lệ | Quyết định được đưa ra đúng hạn với đủ ngữ cảnh |

Không nên giả định mọi người dùng đều đi qua cùng một giao diện. Developer có thể dùng portal hoặc CLI; pipeline có thể gọi API; on-call có thể dùng trang vận hành. Nếu các kênh thực hiện cùng một mục tiêu, cần đo outcome tương đương và gắn chúng với cùng định nghĩa journey.

## 3. Xác định điểm bắt đầu và kết thúc của mỗi hành trình

Một journey cần có trigger, các bước chính, điều kiện hoàn tất và điều kiện thất bại. Ranh giới không rõ sẽ khiến số liệu khó so sánh và dễ bị tối ưu sai.

Ví dụ hành trình tạo service:

- **Bắt đầu:** người dùng gửi yêu cầu tạo service hợp lệ sau khi chọn template và project.
- **Các bước:** xác thực quyền, kiểm tra tên và policy, tạo repository, áp dụng template, đăng ký catalog, provision tài nguyên ban đầu và cấu hình pipeline.
- **Kết thúc thành công:** service có repository và catalog entry hợp lệ, tài nguyên bắt buộc đã sẵn sàng, pipeline có thể chạy theo contract đã công bố.
- **Thất bại:** workflow bị từ chối do policy, một bước bắt buộc không hoàn tất trong thời hạn, hoặc kết quả không thể sử dụng.

Một yêu cầu bị từ chối vì người dùng không có quyền không nhất thiết là lỗi availability của IDP. Cần phân biệt request không hợp lệ hoặc bị policy từ chối với lỗi hệ thống khiến một request hợp lệ không thể hoàn thành. Định nghĩa này phải được thống nhất trước khi tính SLI.

Với hành trình có approval, cần quyết định thời gian chờ người phê duyệt có nằm trong latency của nền tảng hay được đo riêng. Có thể báo cáo cả thời gian end-to-end mà người dùng trải nghiệm và thời gian xử lý kỹ thuật sau khi approval đã có. Không nên loại bỏ thời gian chờ mà người dùng thực sự phải chịu mà không giải thích.

## 4. Lập danh sách các hành trình quan trọng của IDP

Một danh sách khởi đầu có thể gồm:

| Hành trình | Điểm bắt đầu | Kết quả hoàn tất |
|---|---|---|
| Khám phá service catalog | Người dùng mở catalog và tìm một offering | Xem được thông tin đúng, mới và đủ để lựa chọn |
| Tạo service từ template | Gửi yêu cầu tạo service hợp lệ | Repository, catalog entry và thành phần khởi tạo đã sẵn sàng |
| Cấp tài nguyên | Yêu cầu database, queue, bucket hoặc runtime | Resource được tạo, policy áp dụng và thông tin kết nối được trả an toàn |
| Triển khai release | Chọn artifact/revision và gửi deploy | Runtime nhận đúng phiên bản và đạt điều kiện rollout đã định |
| Thay đổi runtime | Gửi yêu cầu scale hoặc thay profile | Cấu hình hiệu lực được áp dụng và trạng thái được xác nhận |
| Lấy credential | Workload yêu cầu secret hoặc certificate được phép | Credential hợp lệ được cấp qua kênh an toàn |
| Đăng nhập và phân quyền | Người dùng bắt đầu SSO | Phiên hợp lệ được tạo và quyền đúng được áp dụng |
| Điều tra sự cố | On-call mở trang dịch vụ hoặc incident context | Có trạng thái, telemetry và hành động phù hợp để xử lý |
| Phục hồi hoặc rollback | Người có quyền khởi tạo workflow phục hồi | Dịch vụ trở về trạng thái mục tiêu và được xác minh |
| Deprovision service | Owner gửi yêu cầu kết thúc vòng đời | Tài nguyên được xử lý theo policy và catalog phản ánh trạng thái cuối |

Danh sách này không phải backlog bắt buộc cho mọi tổ chức. Hãy chọn hành trình dựa trên mức độ thường xuyên, tác động khi thất bại, số lượng người dùng và vai trò của IDP trong công việc hàng ngày.

## 5. Ưu tiên hành trình theo tác động

Không thể đo sâu mọi hành trình ngay từ đầu. Nên ưu tiên những hành trình mà sự cố gây cản trở lớn cho hoạt động phát triển hoặc vận hành.

Các yếu tố để xếp hạng:

- **Tầm quan trọng:** hành trình có hỗ trợ công việc cốt lõi hay chỉ là tiện ích phụ?
- **Tần suất:** có bao nhiêu developer, service hoặc pipeline sử dụng?
- **Tác động khi lỗi:** có chặn phát triển, phát hành, xử lý incident hoặc thu hồi quyền không?
- **Thời gian chờ:** người dùng có bị chặn hoàn toàn hay có thể làm việc khác?
- **Khả năng thay thế:** có workaround an toàn và được hỗ trợ không?
- **Rủi ro:** lỗi có thể gây mất dữ liệu, cấp sai quyền hoặc ảnh hưởng production không?
- **Phụ thuộc:** hành trình có đi qua nhiều hệ thống mà IDP cần phối hợp không?

Một ma trận ưu tiên minh họa:

| Hành trình | Tần suất | Tác động khi lỗi | Ưu tiên đo ban đầu |
|---|---|---|---|
| Đăng nhập và lấy quyền truy cập | Cao | Rất cao; người dùng không vào được nền tảng | Rất cao |
| Tạo service mới | Trung bình/cao | Cao; onboarding bị chặn | Cao |
| Triển khai release | Cao | Rất cao; thay đổi không đến runtime | Rất cao |
| Cấp tài nguyên phụ trợ | Trung bình/cao | Cao; ứng dụng không thể hoạt động đầy đủ | Cao |
| Khám phá catalog | Cao | Trung bình; có thể có đường thay thế trong ngắn hạn | Cao |
| Xem dashboard nâng cao | Trung bình | Trung bình; ảnh hưởng điều tra nhưng có thể dùng nguồn khác | Trung bình |
| Deprovision tài nguyên thử nghiệm | Thấp | Thường thấp, nhưng có thể cao nếu xóa nhầm dữ liệu | Theo rủi ro |

Đừng chỉ xếp hạng theo tần suất. Một hành trình ít dùng như thu hồi credential bị lộ hoặc restore dữ liệu có thể có tác động rất lớn và cần SLI riêng.

## 6. Vẽ bản đồ hành trình và các dependency

Journey map mô tả các bước người dùng nhìn thấy cùng với các hệ thống thực hiện phía sau. Nó giúp xác định nơi đặt instrumentation và những dependency có thể làm hành trình thất bại.

Ví dụ hành trình tạo service:

```mermaid
flowchart TD
    A[Chọn template và project] --> B[Đăng nhập và kiểm tra quyền]
    B --> C[Validate yêu cầu và policy]
    C --> D[Tạo repository]
    D --> E[Render template và cấu hình]
    E --> F[Đăng ký service catalog]
    F --> G[Provision resource]
    G --> H[Tạo pipeline và quyền workload]
    H --> I[Kiểm tra trạng thái sẵn sàng]
    I --> J[Service có thể bắt đầu phát triển]
```

Với từng bước, ghi lại:

- Người dùng nhìn thấy hành động hoặc trạng thái gì.
- API, worker hoặc hệ thống nào thực hiện.
- Dependency đồng bộ và bất đồng bộ.
- Điều kiện thành công, lỗi có thể retry và lỗi cần can thiệp.
- Thời gian bắt đầu/kết thúc và correlation ID.
- Bước nào là critical path và bước nào có thể chạy song song.

Không nên cộng thời gian của mọi component để suy ra journey latency nếu chúng chạy song song. Cần đo từ trigger đến outcome ở cấp journey; component spans chỉ dùng để phân rã thời gian và xác định critical path.

## 7. Định nghĩa SLI về độ sẵn sàng của hành trình

Service Level Indicator (SLI) là phép đo định lượng một khía cạnh chất lượng. Với journey, availability nên phản ánh tỷ lệ lần thử hợp lệ hoàn thành outcome trong điều kiện đã định nghĩa.

Một định nghĩa tổng quát:

\[
\text{Journey Availability} = \frac{\text{Số lần thử hợp lệ hoàn tất thành công}}{\text{Tổng số lần thử hợp lệ}} \times 100\%
\]

Trước khi dùng công thức, cần xác định:

- Request nào được xem là một lần thử hợp lệ.
- Những lỗi do người dùng nhập sai hoặc thiếu quyền có bị loại khỏi mẫu số không.
- Timeout của nền tảng, lỗi dependency và lỗi workflow được phân loại thế nào.
- Một journey bị retry nội bộ nhiều lần được tính là một lần thử của người dùng hay nhiều lần operation.
- Khi người dùng hủy yêu cầu, kết quả được ghi nhận ra sao.
- Journey async được xem là thành công tại thời điểm ACK hay khi outcome cuối cùng sẵn sàng.

Đối với journey cấp tài nguyên, HTTP `202 Accepted` chỉ chứng minh yêu cầu đã được tiếp nhận. Nếu mục tiêu là resource usable, success phải được ghi khi resource đạt trạng thái sẵn sàng và contract hậu điều kiện đã đạt. Có thể đo thêm acceptance availability riêng để phân biệt lỗi tiếp nhận với lỗi thực thi.

## 8. Định nghĩa SLI về thời gian đáp ứng

Response time cần được đo từ góc nhìn của người dùng. Với thao tác đồng bộ, đó có thể là thời gian từ khi gửi request đến khi nhận kết quả. Với workflow bất đồng bộ, cần tách thời gian nhận yêu cầu, thời gian chờ queue, thời gian thực thi và thời gian đến khi outcome hoàn tất.

| Chỉ số thời gian | Định nghĩa |
|---|---|
| Acknowledgement latency | Từ lúc gửi yêu cầu đến khi IDP xác nhận đã tiếp nhận |
| Queue wait | Từ lúc yêu cầu được xếp hàng đến khi worker bắt đầu xử lý |
| Execution duration | Thời gian thực thi workflow hoặc operation |
| End-to-end completion time | Từ trigger người dùng đến khi outcome sử dụng được |
| Time to first useful feedback | Từ lúc bắt đầu đến khi người dùng nhận trạng thái hoặc kết quả hữu ích đầu tiên |

Không nên dùng acknowledgement latency thay cho end-to-end completion time nếu người dùng phải chờ workflow hoàn tất. Ngược lại, không nên cộng thời gian chờ approval của con người vào SLI xử lý kỹ thuật mà không tách riêng. Báo cáo cả hai giúp biết độ trễ đến từ nền tảng, dependency hay quy trình tổ chức.

## 9. Dùng percentile thay vì chỉ nhìn giá trị trung bình

Thời gian trung bình có thể che giấu một nhóm nhỏ người dùng phải chờ rất lâu. Nên theo dõi các percentile như p50, p90, p95 và p99 theo từng journey.

- **p50:** trải nghiệm của lần thử ở giữa phân phối.
- **p90/p95:** phản ánh phần đuôi chậm mà nhiều người dùng có thể cảm nhận.
- **p99:** hữu ích với hành trình quan trọng hoặc khối lượng lớn, nhưng cần đủ mẫu và cách tính phù hợp.

Ví dụ, 95% lần tạo service hoàn tất trong 4 phút nhưng 5% còn lại mất 25 phút. Nếu chỉ báo cáo trung bình, nhóm có thể không nhận ra một số template hoặc dependency có vấn đề.

Percentile cần được tính trên phân phối của từng cửa sổ và tập mẫu đã định nghĩa. Không nên lấy trung bình p95 của nhiều instance hoặc nhiều ngày để tạo một p95 tổng hợp; hãy dùng histogram/bucket phù hợp hoặc dữ liệu gốc để tính percentile đúng.

## 10. Đo hành trình bất đồng bộ và trạng thái cuối

Nhiều thao tác IDP trả kết quả tiếp nhận trước rồi tiếp tục qua queue và worker. Journey cần có định danh ổn định như `requestId` hoặc `operationId` để liên kết các sự kiện.

Một vòng đời điển hình:

```text
Submitted -> Accepted -> Queued -> Running -> Verifying -> Succeeded
                                      |              |
                                      +-> Retrying   +-> Failed
```

Đối với mỗi lần thử, ghi nhận:

- `startedAt`: thời điểm người dùng khởi tạo.
- `acceptedAt`: thời điểm IDP xác nhận tiếp nhận.
- `executionStartedAt`: thời điểm worker bắt đầu.
- `completedAt`: thời điểm outcome cuối cùng được xác nhận.
- `status` và `reasonCode`: kết quả và nguyên nhân phân loại.
- `serviceId`, `environment`, `templateId` hoặc resource ID liên quan.

Nếu workflow bị hủy hoặc hết hạn, cần quy định đó là outcome nào. Một operation bị người dùng chủ động hủy sau khi đã nhận đủ kết quả trung gian không nhất thiết là lỗi nền tảng. Một operation timeout vì worker không xử lý được thì cần được tính vào lỗi availability theo contract.

## 11. Thiết kế SLO theo mức quan trọng của journey

Service Level Objective (SLO) là mục tiêu đặt cho SLI trong một cửa sổ thời gian. Không nên áp cùng một SLO cho mọi hành trình. Đăng nhập, triển khai production và xem tài liệu có tác động khác nhau.

Ví dụ mục tiêu minh họa:

| Journey | Availability SLO | Response/completion SLO |
|---|---:|---|
| Đăng nhập portal | 99,9% trong 30 ngày | p95 hoàn tất đăng nhập dưới 3 giây, không tính thời gian người dùng tương tác MFA |
| Tìm kiếm service catalog | 99,9% trong 30 ngày | p95 dưới 1 giây |
| Tạo service từ template | 99,5% trong 30 ngày | 90% hoàn tất trong 5 phút với template chuẩn |
| Provision database | 99,5% trong 30 ngày | 90% hoàn tất trong 8 phút cho tier chuẩn |
| Deploy release | 99,9% trong 30 ngày | 95% rollout hoàn tất trong 10 phút với workload chuẩn |
| Lấy credential runtime | 99,95% trong 30 ngày | p95 dưới 2 giây cho credential đã được phép |

Các con số chỉ là ví dụ để minh họa cách diễn đạt SLO. Mục tiêu thực tế cần dựa trên dữ liệu baseline, nhu cầu developer, khả năng của dependency và chi phí đạt được. SLO quá cao có thể tạo chi phí lớn mà không cải thiện đáng kể trải nghiệm; SLO quá thấp khiến nền tảng không đáp ứng kỳ vọng công việc.

## 12. Tính error budget và dùng nó để ưu tiên cải tiến

Error budget là phần lỗi cho phép tương ứng với SLO trong cửa sổ đánh giá. Nếu SLO availability là 99,9%, budget lỗi là 0,1% số lần thử hợp lệ trong cửa sổ đó.

Error budget giúp nhóm cân bằng tốc độ thay đổi và độ tin cậy:

- Khi budget còn khỏe, nhóm có thể tiếp tục phát hành và thử nghiệm theo quy trình bình thường.
- Khi budget tiêu thụ nhanh, nhóm nên ưu tiên xử lý nguyên nhân gây lỗi và giảm rủi ro thay đổi.
- Khi budget cạn, tổ chức có thể tạm hoãn thay đổi rủi ro cao theo policy đã thống nhất, ngoại trừ sửa lỗi hoặc biện pháp giảm tác động cần thiết.

Với journey có số lần thử thấp, tỷ lệ phần trăm có thể biến động mạnh. Có thể dùng cửa sổ dài hơn, số lượng lỗi tuyệt đối, phân tích theo event hoặc SLO dựa trên thời gian. Cần chọn phương pháp phù hợp với volume và tác động; không nên diễn giải một lần thất bại thành suy giảm dài hạn nếu mẫu quá nhỏ.

## 13. Đo riêng các bước và dependency để giải thích journey

Journey SLI cho biết kết quả; trace và operation metrics giải thích bước nào gây chậm hoặc thất bại. Nên phân rã theo các dependency chính nhưng giữ định nghĩa journey đầu-cuối làm thước đo chính.

Ví dụ hành trình tạo service:

| Bước | Dependency | Metric hỗ trợ |
|---|---|---|
| Xác thực và authorize | Organizational IdP, policy engine | Login latency, authorization latency, deny/error rate |
| Tạo repository | Git provider API | API latency, rate limit, provider error rate |
| Render template | Template service, artifact store | Render duration, validation failure, template fetch latency |
| Provision resource | Workflow engine, cloud API | Queue wait, execution duration, cloud API throttling |
| Cấu hình pipeline | CI/CD provider | Pipeline creation latency, webhook lag, setup failure |
| Đăng ký catalog | Catalog database/API | Write latency, conflict rate, read-after-write visibility |

Không nên mặc định dependency có latency cao nhất luôn là nguyên nhân chính. Một bước có thể chạy song song; một bước nhanh nhưng thất bại thường xuyên cũng có thể là điểm nghẽn. Dùng distributed trace hoặc correlation ID để tái dựng critical path của từng operation.

## 14. Kết hợp synthetic monitoring và dữ liệu sử dụng thực tế

Synthetic monitoring chạy các hành trình giả lập theo lịch hoặc theo vùng để kiểm tra hệ thống ngay cả khi không có người dùng thật. Real User Monitoring (RUM) hoặc telemetry từ portal/CLI phản ánh trải nghiệm thực tế.

| Phương pháp | Ưu điểm | Giới hạn |
|---|---|---|
| Synthetic journey | Có thể kiểm tra định kỳ, kiểm soát dữ liệu và phát hiện sự cố sớm | Không đại diện mọi persona, tải và dữ liệu thực |
| Real user telemetry | Phản ánh hành vi và môi trường thật | Chỉ có dữ liệu khi có người dùng; cần bảo vệ quyền riêng tư |
| Server-side workflow events | Đo chính xác queue, execution và outcome | Không phản ánh toàn bộ trải nghiệm trình duyệt hoặc CLI |
| Support/ticket signals | Bổ sung phản hồi khi người dùng gặp khó khăn | Có độ trễ và phụ thuộc việc người dùng báo cáo |

Synthetic test nên dùng tài khoản, project và resource thử nghiệm riêng. Không tạo đơn hàng, thanh toán, production resource hoặc credential thật nếu không có môi trường sandbox và cơ chế dọn dẹp. Các lần synthetic cần được đánh dấu riêng để không làm sai usage metrics hoặc tính trùng với traffic người dùng.

## 15. Chọn journey synthetic có giá trị

Không cần mô phỏng mọi thao tác. Hãy chọn những hành trình đại diện cho khả năng cốt lõi và có thể chạy an toàn, ổn định.

Ví dụ:

- Đăng nhập bằng test identity và mở service catalog.
- Tìm một template được duy trì và kiểm tra metadata.
- Tạo service thử nghiệm trong project sandbox rồi xác nhận repository/catalog entry.
- Provision một resource nhỏ có TTL và kiểm tra trạng thái ready.
- Deploy một image mẫu vào namespace thử nghiệm và xác nhận rollout.
- Lấy secret thử nghiệm qua workload identity và xác minh response không lộ giá trị trong log.

Synthetic journey cần có timeout, retry policy và cleanup. Nếu cleanup thất bại, phải cảnh báo và giữ resource ID để xử lý; không để mỗi lần kiểm tra tạo thêm tài nguyên tồn tại vô thời hạn. Lịch chạy nên đủ thường xuyên để phát hiện sự cố nhưng không gây tải đáng kể lên hệ thống được kiểm tra.

## 16. Đo theo region, tenant và loại dịch vụ

Số liệu tổng hợp có thể che giấu vấn đề cục bộ. Một tenant có quota thấp, một region có API cloud chậm hoặc một loại template bị lỗi có thể ảnh hưởng một nhóm người dùng mà không làm SLI toàn nền tảng thay đổi rõ rệt.

Các chiều phân tích hữu ích:

- Environment: development, staging, production.
- Region hoặc zone nếu nền tảng phục vụ nhiều khu vực.
- Service tier hoặc criticality class.
- Template ID và version.
- Resource type hoặc provider.
- Tenant/project/team ở dạng định danh nội bộ được kiểm soát.
- Kênh sử dụng: portal, CLI, API hoặc automation.

Không đưa email, username, raw URL hoặc request ID có cardinality cao vào metric label. Các định danh chi tiết nên nằm trong trace hoặc log có phân quyền. Dashboard cần dùng các chiều có giá trị phân tích và giới hạn cardinality để tránh tăng chi phí telemetry.

## 17. Xác định điều gì được tính là lỗi của nền tảng

Journey có thể thất bại vì nhiều nguyên nhân. Để SLI có ý nghĩa, cần phân loại lỗi theo trách nhiệm và trải nghiệm người dùng.

| Nhóm kết quả | Ví dụ | Cách tính thường gặp |
|---|---|---|
| Success | Outcome hoàn tất theo contract | Tính là thành công |
| Platform failure | API timeout, worker crash, internal error | Tính là lỗi journey |
| Dependency failure | Git provider hoặc cloud API lỗi sau retry policy | Thường tính là lỗi nếu IDP cam kết hoàn tất journey phụ thuộc đó |
| User input invalid | Tên service sai quy tắc, field bắt buộc thiếu | Không tính vào denominator availability; theo dõi validation quality riêng |
| Authorization denied | Người dùng không có quyền | Không tính là platform failure; theo dõi policy/permission UX riêng |
| User canceled | Người dùng chủ động hủy trước khi hoàn tất | Phân loại riêng; không tự động coi là lỗi nền tảng |
| Approval pending | Chờ người có thẩm quyền | Đo riêng thời gian chờ approval và thời gian xử lý kỹ thuật |
| Unknown/telemetry missing | Không có trạng thái cuối hoặc mất event | Không được mặc định thành success; cần metric về dữ liệu thiếu và reconciliation |

Việc loại một nhóm kết quả khỏi SLI phải có lý do rõ và không được dùng để che giấu lỗi phụ thuộc. Nếu cloud provider là dependency thiết yếu của hành trình cấp tài nguyên, người dùng vẫn cảm nhận được lỗi dù nguồn gốc nằm ngoài IDP. Có thể theo dõi cả end-to-end journey SLI và platform-internal SLI để phân biệt trách nhiệm, nhưng không nên chỉ báo cáo chỉ số nội bộ rồi bỏ qua trải nghiệm thực tế.

## 18. Đo thời gian chờ approval và công việc thủ công

Một số journey cần con người phê duyệt, ví dụ cấp quyền production hoặc tạo resource có chi phí cao. Thời gian từ lúc yêu cầu đến lúc hoàn tất có thể gồm:

- Thời gian xác thực và kiểm tra policy.
- Thời gian chờ approver.
- Thời gian xử lý workflow sau approval.
- Thời gian chờ dependency hoặc quota/capacity.
- Thời gian xác minh hậu điều kiện.

Nên báo cáo end-to-end elapsed time cùng các thành phần này. Nếu p95 tăng do approval chậm, nhóm nền tảng không nên kết luận workflow engine chậm. Ngược lại, nếu người dùng phải đợi một quy trình approval kéo dài, trải nghiệm vẫn bị ảnh hưởng và cần cải thiện quy trình tổ chức hoặc hướng dẫn người dùng.

Với tác vụ tự phục vụ có thể tự động hóa an toàn, số lượng ticket hoặc bước can thiệp thủ công là một chỉ số bổ sung. Tỷ lệ phải chuyển ticket cao có thể cho thấy action catalog thiếu chức năng, policy chưa rõ hoặc workflow thường xuyên thất bại.

## 19. Thiết kế instrumentation nhất quán cho mọi kênh

Để đo journey qua portal, CLI, API và automation, cần một mô hình event/trace thống nhất. Mỗi lần thử nên có định danh riêng và các event quan trọng được ghi nhận ở cả client và server.

Các thuộc tính gợi ý:

- `journey.name` và `journey.version`.
- `journey.run_id` hoặc `operation.id`.
- `service.id`, `environment.id`, `project.id`.
- `actor.type` ở dạng user/workload/automation, không cần ghi thông tin cá nhân thô.
- `channel` như portal, CLI hoặc API.
- `started_at`, `accepted_at`, `completed_at`.
- `outcome` và `reason_code`.
- `template.id`, `resource.type` hoặc `release.id` khi phù hợp.
- `trace_id`/`span_id` để liên kết dependency.

OpenTelemetry có thể dùng để chuẩn hóa traces, metrics và logs. Span của từng bước nên mang parent/child relationship phù hợp; event nghiệp vụ đánh dấu các mốc như `request.accepted`, `provision.started` và `service.ready`. Không dùng trace ID làm metric label; giữ nó trong trace/log để drill down.

## 20. Trình bày dashboard theo outcome của developer

Dashboard độ tin cậy IDP nên bắt đầu bằng các journey quan trọng và cho phép đi sâu đến nguyên nhân.

Một service/platform overview có thể gồm:

1. **Journey availability:** tỷ lệ hoàn tất của các hành trình ưu tiên trong cửa sổ SLO.
2. **Journey completion time:** p50/p95/p99 và tỷ lệ hoàn tất trong mục tiêu.
3. **Volume:** số lần thử hợp lệ theo journey và kênh.
4. **Failures:** lỗi theo reason code, dependency và bước thất bại.
5. **Backlog:** queue age, số workflow đang chờ và thời gian chờ worker.
6. **Approval/manual wait:** thời gian chờ người phê duyệt hoặc ticket.
7. **Dependency health:** Git provider, IdP, cloud API, registry và workflow engine.
8. **Recent changes:** release, policy, template và cấu hình nền tảng vừa thay đổi.
9. **Error budget:** mức tiêu thụ và xu hướng theo từng journey SLO.

Biểu đồ cần có đơn vị, cửa sổ thời gian, số mẫu và định nghĩa outcome. Nếu một journey có ít lượt thử, hiển thị số lượng mẫu để người xem không diễn giải quá mức một percentile không ổn định.

## 21. Cảnh báo dựa trên tác động của journey

Cảnh báo nên phản ánh sự suy giảm mà người dùng cảm nhận và giúp người trực biết hành động tiếp theo. Một số mẫu:

- Availability của đăng nhập giảm dưới ngưỡng trong nhiều cửa sổ.
- p95 thời gian tạo service vượt SLO và backlog workflow tăng.
- Tỷ lệ deploy hoàn tất giảm hoặc rollout thất bại tăng ở production.
- Credential issuance thất bại hoặc latency tăng trên journey nhạy cảm.
- Journey phục hồi có tỷ lệ lỗi cao trong khi incident đang mở.
- Reconciliation phát hiện nhiều operation không có trạng thái cuối.

Kết hợp symptom alert ở journey với cause alert ở dependency. Tránh cảnh báo mỗi lần một worker restart nếu chưa có tác động; nhưng cần cảnh báo nếu nhiều workflow bị kẹt dù component health chưa vượt ngưỡng. Alert nên có owner, runbook, dashboard và mức độ theo service tier.

## 22. Ví dụ: đo hành trình tạo service từ template

Một developer chọn template `http-service` trong catalog và yêu cầu tạo service `orders-api` ở project `commerce`. Journey được định nghĩa bắt đầu khi IDP nhận request hợp lệ và kết thúc khi repository, catalog entry, pipeline và tài nguyên khởi tạo đã sẵn sàng theo contract.

IDP tạo `journeyRunId` và ghi mốc thời gian cho validate, repository creation, template rendering, catalog registration, provisioning và pipeline setup. Endpoint trả `202 Accepted` sau khi yêu cầu được lưu bền vững. Portal hiển thị trạng thái workflow và thời gian dự kiến dựa trên baseline, nhưng SLI completion chỉ được ghi khi outcome cuối cùng đạt.

Trong một tuần, có 1.000 lần thử hợp lệ. 985 lần hoàn tất, 10 lần thất bại do lỗi Git provider sau retry, 5 lần timeout do worker không xử lý được. Journey availability là 98,5% nếu các lỗi dependency được tính trong contract end-to-end. Các request bị từ chối do tên service không hợp lệ hoặc người dùng thiếu quyền được theo dõi riêng, không tính vào mẫu số này.

Thời gian hoàn tất của các lần thành công có p50 là 3 phút, p95 là 7 phút và p99 là 14 phút. Trace cho thấy p95 tăng chủ yếu ở bước provision database, trong khi repository creation ổn định. Nhóm nền tảng có thể tập trung cải thiện capacity hoặc API integration của provisioning thay vì tối ưu portal.

## 23. Ví dụ: đo hành trình triển khai release

Một service owner chọn artifact digest đã xác minh và triển khai vào staging. Journey bắt đầu khi yêu cầu deploy được chấp nhận và kết thúc khi runtime chạy đúng digest, rollout đạt điều kiện sẵn sàng và health gate hoàn tất.

Các mốc nên ghi:

- Request accepted.
- Approval completed nếu có.
- Deployment controller nhận desired revision.
- Reconciliation bắt đầu và kết thúc.
- Rollout đạt replica/condition mục tiêu.
- Smoke test và health gate hoàn tất.

Nếu pipeline build thành công nhưng controller không nhận desired state, journey deploy chưa hoàn tất. Nếu rollout thành công nhưng health gate thất bại, kết quả journey cũng không nên được ghi thành success nếu contract yêu cầu xác minh health. Tách stage metrics giúp xác định lỗi ở CI, controller, runtime hay ứng dụng.

## 24. Tránh các sai lệch thường gặp khi đo journey

- **Chỉ đo API response:** bỏ qua thời gian queue và workflow thực thi.
- **Đánh dấu thành công khi ACK:** yêu cầu được tiếp nhận nhưng chưa tạo ra kết quả sử dụng được.
- **Gộp mọi loại lỗi:** không phân biệt input invalid, authorization deny, dependency failure và platform failure.
- **Chỉ đo trung bình:** che giấu tail latency và trải nghiệm của nhóm người dùng chậm nhất.
- **Không tính approval wait riêng:** làm sai lệch đánh giá hiệu năng kỹ thuật hoặc che khuất thời gian chờ thực tế.
- **Chỉ dùng synthetic:** không phản ánh mọi template, tenant và tải thật.
- **Chỉ dùng telemetry người dùng:** có thể không phát hiện sự cố khi không có traffic.
- **Cộng thời gian các bước song song:** làm journey duration lớn hơn thực tế.
- **Không xử lý event thiếu:** workflow có thể hoàn tất nhưng SLI không được cập nhật hoặc bị ghi trùng.
- **Dùng metric label cardinality cao:** làm tăng chi phí và giảm khả năng truy vấn.
- **Đặt SLO không có baseline:** mục tiêu không phản ánh nhu cầu hoặc năng lực thực tế.

## 25. Mẫu xác định và đo một journey

Trước khi đưa journey vào SLO, nhóm nền tảng và đại diện developer có thể thống nhất các mục sau:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Persona | Ai thực hiện hành trình và qua kênh nào? |
| User outcome | Người dùng cần đạt kết quả gì để tiếp tục công việc? |
| Start/end | Trigger, điều kiện thành công và điểm kết thúc được định nghĩa ra sao? |
| Valid attempt | Request nào được tính vào mẫu số? |
| Failure taxonomy | Input error, permission deny, dependency failure và platform failure được phân loại thế nào? |
| Availability SLI | Outcome nào được xem là thành công? |
| Latency SLI | Đo ACK, execution hay end-to-end completion? |
| Async states | Queue, approval, retry, cancel và timeout được xử lý ra sao? |
| Critical path | Các bước tuần tự/song song và dependency chính là gì? |
| SLO | Mục tiêu và cửa sổ đánh giá dựa trên baseline nào? |
| Telemetry | Journey ID, timestamps, outcome, trace và reason code được ghi ở đâu? |
| Synthetic | Có thể kiểm tra an toàn bằng tài khoản/resource sandbox nào? |
| Segmentation | Có cần phân tích theo region, tenant, template hoặc service tier không? |
| Alert/runbook | Khi SLI suy giảm, ai nhận cảnh báo và hành động gì? |
| Privacy/cost | Dữ liệu nào cần loại bỏ, sampling và retention ra sao? |

Xác định các hành trình quan trọng cần đo độ sẵn sàng và thời gian đáp ứng giúp IDP tập trung vào kết quả mà developer và operator thực sự cần. Khi mỗi journey có ranh giới rõ, outcome có thể kiểm chứng, SLI/SLO phù hợp và telemetry liên kết xuyên các bước, nhóm nền tảng có thể ưu tiên cải tiến đúng điểm nghẽn, phát hiện suy giảm sớm và chứng minh độ tin cậy bằng trải nghiệm đầu-cuối thay vì chỉ bằng trạng thái của từng thành phần.
