# Đánh giá thời gian chạy, tỷ lệ lỗi và mức thay đổi thủ công

Infrastructure as Code (IaC) giúp mô tả và tái tạo hạ tầng bằng mã, nhưng chất lượng vận hành không thể chỉ đánh giá bằng việc pipeline có chạy thành công hay không. Một quy trình IaC có thể triển khai đúng nhưng mất quá nhiều thời gian, thường xuyên thất bại khi apply, hoặc liên tục phải sửa tài nguyên thủ công sau triển khai. Những dấu hiệu này ảnh hưởng đến tốc độ phát hành, độ tin cậy, khả năng kiểm soát thay đổi và chi phí cloud.

Để đánh giá quy trình, nhóm cần theo dõi ít nhất ba nhóm chỉ số: **thời gian chạy**, **tỷ lệ lỗi** và **mức thay đổi thủ công**. Các chỉ số này cần được thu thập cùng ngữ cảnh về module, môi trường, phiên bản mã, người khởi tạo và tài nguyên bị tác động. Khi kết hợp với dữ liệu chi phí, audit log và kết quả kiểm tra drift, nhóm có thể xác định điểm nghẽn và ưu tiên cải thiện dựa trên bằng chứng.

## 1. Ba nhóm chỉ số phản ánh điều gì?

Ba nhóm chỉ số trả lời ba câu hỏi vận hành khác nhau:

| Nhóm chỉ số | Câu hỏi | Ví dụ |
|---|---|---|
| Thời gian chạy | Một thay đổi IaC mất bao lâu để kiểm tra, lập plan và triển khai? | Thời gian plan/apply p50, p95 |
| Tỷ lệ lỗi | Bao nhiêu lần chạy không hoàn thành theo kết quả mong đợi? | Tỷ lệ plan thất bại, apply thất bại |
| Thay đổi thủ công | Có bao nhiêu thay đổi tác động đến tài nguyên được quản lý nhưng không đi qua pipeline IaC? | Số sự kiện thay đổi ngoài quy trình mỗi tháng |

Không nên gộp ba nhóm thành một điểm số duy nhất. Một pipeline có thể rất nhanh nhưng lỗi nhiều; một pipeline ổn định có thể vẫn tạo ra nhiều thay đổi thủ công; một nhóm có ít thay đổi thủ công nhưng thời gian phục hồi sự cố quá dài.

Các chỉ số cần được phân tích theo môi trường và phạm vi sở hữu. Production, staging và development có mức kiểm soát khác nhau; một module mạng dùng chung cũng không nên được so sánh trực tiếp với module ứng dụng nhỏ nếu không chuẩn hóa theo quy mô và loại công việc.

## 2. Đo thời gian chạy của quy trình IaC

Thời gian chạy là khoảng thời gian một hoạt động hoặc pipeline cần để hoàn thành. Với IaC, nên tách thời gian chờ và thời gian thực thi để xác định đúng điểm nghẽn.

Một lần chạy CI/CD có thể gồm:

1. Chờ runner hoặc agent.
2. Checkout mã và tải dependency.
3. Khởi tạo Terraform và provider.
4. Format, validate và kiểm tra policy.
5. Tạo plan.
6. Chờ review hoặc approval.
7. Apply.
8. Kiểm tra sau triển khai và cleanup.

Không nên dùng một số đo tổng duy nhất để kết luận Terraform chậm. Thời gian chờ approval có thể dài nhưng không phải thời gian CPU hoặc API của Terraform; ngược lại, apply có thể mất lâu do cloud API hoặc tài nguyên cần khởi tạo.

### 2.1. Các phép đo nên thu thập

| Chỉ số | Cách hiểu | Mục đích |
|---|---|---|
| Pipeline duration | Từ lúc job/pipeline bắt đầu thực thi đến khi kết thúc | Đánh giá thời gian toàn quy trình |
| Queue time | Thời gian chờ runner trước khi bắt đầu | Phát hiện thiếu runner hoặc giới hạn concurrency |
| Init duration | Thời gian tải và khởi tạo provider/module | Phát hiện dependency hoặc cache chậm |
| Validation duration | Thời gian format, validate và policy checks | Đánh giá chi phí kiểm tra trước plan |
| Plan duration | Thời gian refresh và tạo kế hoạch | Theo dõi quy mô state, API latency và dependency |
| Approval wait | Thời gian từ khi plan sẵn sàng đến khi được duyệt | Đánh giá quy trình review |
| Apply duration | Thời gian thực hiện thay đổi tài nguyên | Theo dõi tốc độ provisioning và cloud API |
| Post-deploy duration | Thời gian smoke test, health check và cleanup | Đánh giá mức hoàn tất sau triển khai |

Cần thống nhất điểm bắt đầu và kết thúc cho mỗi phép đo. Ví dụ, plan duration bắt đầu khi lệnh `terraform plan` được gọi và kết thúc khi lệnh trả kết quả; không tính thời gian chờ người review.

### 2.2. Dùng percentile thay vì chỉ dùng trung bình

Thời gian trung bình có thể che khuất những lần chạy rất chậm. Nên theo dõi:

- **p50:** một nửa số lần chạy hoàn thành trong thời gian này hoặc nhanh hơn; đại diện trải nghiệm điển hình.
- **p90/p95:** phần lớn lần chạy hoàn thành trong khoảng này; giúp nhận diện đuôi phân phối chậm.
- **p99:** hữu ích khi có đủ dữ liệu và cần theo dõi các trường hợp hiếm nhưng ảnh hưởng lớn.

Ví dụ, p50 plan duration là 2 phút nhưng p95 là 18 phút. Điều đó cho thấy đa số plan nhanh, song một nhóm thay đổi hoặc state có thể gặp độ trễ đáng kể. Nhóm cần phân tích theo module, số resource, provider API, refresh và backend lock.

Không nên so sánh p95 từ vài lần chạy với p95 từ hàng nghìn lần chạy như thể độ tin cậy giống nhau. Dashboard nên hiển thị cả số lượng mẫu và khoảng thời gian đo.

### 2.3. Chuẩn hóa phép đo

Để so sánh công bằng, nên phân nhóm theo:

- Module hoặc root module.
- Môi trường và cloud account/project.
- Loại hoạt động: plan, apply, destroy, refresh-only.
- Quy mô thay đổi: số resource được đọc, tạo, sửa, thay thế hoặc xóa.
- Loại provider và vùng triển khai.
- Pipeline trigger: pull request, release, lịch định kỳ hoặc xử lý sự cố.

Một plan chỉ thay đổi một tag không nên được so trực tiếp với plan tạo một cụm database và nhiều subnet. Có thể theo dõi thời gian theo nhóm quy mô hoặc theo số resource thay đổi, nhưng không nên giả định thời gian tăng tuyến tính với số resource.

## 3. Đo tỷ lệ lỗi của pipeline và Terraform

Tỷ lệ lỗi cho biết tần suất một hoạt động không đạt kết quả mong đợi. Cần định nghĩa rõ một lần chạy được tính là thành công, thất bại, bị hủy hay bị bỏ qua.

Công thức cơ bản:

\[
\text{Failure Rate} =
\frac{\text{Số lần chạy thất bại}}
{\text{Tổng số lần chạy đã kết thúc được tính}}
\times 100\%
\]

Ví dụ trong một tháng có 200 lần apply đã kết thúc, trong đó 10 lần thất bại:

\[
\frac{10}{200}\times100\%=5\%
\]

Tỷ lệ 5% chỉ có ý nghĩa nếu mẫu số được xác định nhất quán. Có thể loại các job bị hủy trước khi bắt đầu thực thi, nhưng nên báo cáo số lần hủy riêng. Các lần retry cần được đếm theo attempt và đồng thời liên kết với cùng một deployment/change request để tránh che giấu lỗi bằng cách chạy lại nhiều lần.

### 3.1. Tách tỷ lệ lỗi theo giai đoạn

Một chỉ số tổng có thể cho thấy xu hướng nhưng không chỉ ra nguyên nhân. Nên phân loại theo giai đoạn:

| Giai đoạn | Nhóm lỗi thường gặp | Hướng điều tra |
|---|---|---|
| Checkout/dependency | Repository không truy cập được, provider download lỗi | Runner, network, registry, version pin |
| Init/backend | Backend permission, lock, sai workspace/key | IAM, backend policy, state lock |
| Validate/test | Cú pháp, kiểu dữ liệu, validation hoặc assertion thất bại | Mã HCL, input contract, test fixture |
| Plan | Provider API, quota, data source, dependency | Quyền đọc, API availability, cấu hình |
| Approval | Bị từ chối hoặc quá thời hạn | Quy trình review, phạm vi thay đổi |
| Apply | Permission denied, quota, timeout, resource conflict | IAM, quota, cloud API, trạng thái thực tế |
| Post-deploy | Health check hoặc smoke test thất bại | Ứng dụng, network, DNS, secret, dependency |

Tách tỷ lệ lỗi plan và apply giúp phân biệt chất lượng cấu hình với khả năng triển khai. Nếu validate/test thất bại nhiều, nhóm nên cải thiện chất lượng mã và feedback sớm. Nếu apply thất bại nhiều nhưng plan ổn định, cần xem xét quyền, quota, API và các điều kiện tại môi trường đích.

### 3.2. Phân loại lỗi theo nguyên nhân

Nên dùng một danh mục nguyên nhân ổn định để báo cáo:

- Lỗi cấu hình hoặc validation.
- Lỗi test hoặc policy.
- Thiếu quyền hoặc sai danh tính.
- Backend/state lock hoặc state không hợp lệ.
- Cloud API, quota hoặc giới hạn dịch vụ.
- Xung đột do thay đổi đồng thời.
- Lỗi dependency, runner hoặc mạng.
- Lỗi ứng dụng trong bước kiểm tra sau triển khai.
- Lỗi quy trình approval hoặc cấu hình pipeline.

Không nên gán mọi lần apply thất bại thành lỗi Terraform. Terraform có thể đã gửi yêu cầu đúng nhưng cloud API từ chối do quota hoặc policy. Phân loại chính xác giúp giao đúng nhóm xử lý.

### 3.3. Phân biệt lỗi với plan có thay đổi

Khi dùng `terraform plan -detailed-exitcode`, mã thoát có ý nghĩa:

| Exit code | Ý nghĩa |
|---|---|
| `0` | Plan thành công, không có thay đổi |
| `1` | Lỗi khi tạo plan |
| `2` | Plan thành công và có thay đổi |

Exit code `2` không phải lỗi. Pipeline cần phân biệt trường hợp có thay đổi cần review với trường hợp lệnh thất bại. Nếu hệ thống ghi nhận code `2` là failed run, failure rate sẽ bị tính sai.

## 4. Đo mức thay đổi thủ công ngoài IaC

Mức thay đổi thủ công phản ánh những thay đổi tác động đến tài nguyên do IaC quản lý nhưng không đi qua quy trình IaC đã được tổ chức phê duyệt.

Nguồn thay đổi có thể gồm:

- Người vận hành chỉnh tài nguyên trên cloud console.
- Lệnh CLI chạy trực tiếp bằng danh tính cá nhân.
- Script hoặc công cụ quản trị độc lập với pipeline.
- Một pipeline khác thay đổi tài nguyên mà không cập nhật state của root module sở hữu.
- Công cụ tự động hoặc controller thay đổi thuộc tính ngoài phạm vi Terraform đang quản lý.

Cần phân biệt thay đổi do con người, thay đổi do hệ thống tự động và thay đổi do dịch vụ cloud tự quản lý. Không phải mọi API event đều là thao tác thủ công cần xử lý.

### 4.1. Định nghĩa một sự kiện thay đổi ngoài quy trình

Cloud audit log thường ghi nhiều API event cho một thao tác của người dùng. Ví dụ một lần chỉnh security group có thể tạo nhiều event liên quan. Nếu đếm mọi event, số lượng thay đổi sẽ bị phóng đại.

Nên lưu cả hai mức:

- **Raw audit event:** sự kiện API gốc để điều tra và truy vết.
- **Change episode:** một thay đổi logic đã được gom nhóm theo resource, actor, thời gian và change request.

Ví dụ, năm API event cùng actor chỉnh một security group trong vài phút có thể được nhóm thành một change episode nếu chúng thuộc cùng thao tác. Quy tắc gom nhóm cần được định nghĩa và áp dụng nhất quán.

Một số chỉ số có thể dùng:

\[
\text{Manual Change Count} =
\text{Số change episode ngoài pipeline IaC đã xác nhận}
\]

\[
\text{Manual Change Rate} =
\frac{\text{Change episode ngoài IaC}}
{\text{Số resource IaC đang quản lý}}
\times 100
\]

Có thể biểu diễn kết quả là số thay đổi ngoài IaC trên 100 resource được quản lý trong một tháng. Khi so sánh nhóm có quy mô khác nhau, cần hiển thị cả số tuyệt đối và tỷ lệ chuẩn hóa.

### 4.2. Xác định nguồn thay đổi

Audit log của cloud provider có thể cung cấp thông tin về danh tính, API action, resource, thời gian và nguồn gọi. Ví dụ:

| Nền tảng | Nguồn audit thường dùng |
|---|---|
| AWS | AWS CloudTrail |
| Azure | Azure Activity Log và các log liên quan |
| Google Cloud | Cloud Audit Logs |

Để phân loại, cần đối chiếu:

- Principal hoặc danh tính đã thực hiện.
- Role/session được assume và nguồn gốc session.
- API action và resource ID.
- Thời điểm và địa chỉ nguồn nếu có.
- User agent hoặc thông tin dịch vụ gọi API.
- Pipeline run ID hoặc change request có liên quan.
- Danh sách resource do IaC quản lý tại thời điểm sự kiện.

Audit log không phải lúc nào cũng cho biết chắc chắn thao tác xuất phát từ console hay CLI; cả hai có thể dùng cùng một role. Nên kết hợp danh tính, session context, pipeline metadata và quy trình change management thay vì chỉ dựa vào một trường user agent.

### 4.3. Không tính nhầm thay đổi tự động

Một số tài nguyên được hệ thống tự điều chỉnh. Ví dụ autoscaling thay đổi số instance, dịch vụ cloud cập nhật metadata hoặc controller điều chỉnh cấu hình do nó sở hữu.

Trước khi tính vào manual change rate, cần xác định:

- Tài nguyên có thuộc phạm vi IaC quản lý không?
- Thuộc tính thay đổi có nằm trong quyền sở hữu của Terraform không?
- Actor là người, pipeline, controller hay dịch vụ cloud?
- Thay đổi có được policy hoặc thiết kế cho phép không?
- Thay đổi có cần cập nhật mã hoặc xử lý drift không?

Có thể duy trì các nhóm riêng: thay đổi thủ công không phê duyệt, thay đổi khẩn cấp được phê duyệt, thay đổi tự động được thiết kế và thay đổi dịch vụ cloud. Cách phân nhóm này giúp dashboard phản ánh đúng rủi ro.

## 5. Kết hợp audit log với Terraform plan và drift detection

Audit log cho biết có API event; Terraform plan cho biết trạng thái quan sát được có khác với cấu hình mong muốn hay không. Hai nguồn bổ sung cho nhau.

Một quy trình đối chiếu có thể là:

1. Lập danh sách resource address và resource ID do từng root module quản lý.
2. Thu thập audit event cho các resource đó.
3. Loại hoặc phân loại các event từ pipeline IaC đã biết.
4. Gom event thành change episode theo quy tắc.
5. Chạy plan định kỳ trên đúng commit, backend, workspace và môi trường.
6. Đối chiếu chênh lệch plan với event và change request.
7. Gắn owner và trạng thái xử lý cho mỗi episode.

`terraform plan` thông thường refresh thông tin từ provider và có thể phát hiện drift. `terraform plan -refresh-only` tập trung vào việc xem thay đổi cần đồng bộ vào state. Refresh-only không tự đưa tài nguyên về cấu hình trong mã; muốn reconcile hạ tầng cần tạo plan thông thường và review hành động.

Một plan có thay đổi không đồng nghĩa mọi thay đổi đều do người chỉnh thủ công. Có thể đó là thay đổi mã mới chưa apply, thay đổi do provider đọc lại, hoặc thay đổi tự động hợp lệ. Vì vậy, cần kết hợp commit history, pipeline run và audit event để xác định nguyên nhân.

## 6. Theo dõi chi phí gắn với vận hành IaC

Chi phí là một phần của quan sát vận hành. IaC có thể tạo tài nguyên nhanh và nhất quán, nhưng một cấu hình sai hoặc một lần apply dở dang cũng có thể để lại tài nguyên tính phí.

Nên theo dõi ít nhất ba khía cạnh:

- **Chi phí tài nguyên:** compute, database, storage, network, log và các dịch vụ được triển khai.
- **Chi phí vận hành pipeline:** runner, build minutes, artifact storage, log retention và công cụ kiểm tra.
- **Chi phí do thay đổi ngoài kế hoạch:** tài nguyên thử nghiệm không được dọn, resource thay thế ngoài dự kiến hoặc môi trường tạm tồn tại quá hạn.

Không nên quy toàn bộ chi phí cloud cho một pipeline run chỉ vì pipeline tạo ra resource. Chi phí thường được ghi nhận theo thời gian sử dụng, mức tiêu thụ và chu kỳ billing. Cần liên kết resource với service, environment, owner và cost center để phân bổ hợp lý.

### 6.1. Gắn nhãn tài nguyên để phân bổ chi phí

Một bộ tag/label nhất quán có thể gồm:

| Tag/label | Ví dụ | Mục đích |
|---|---|---|
| `Service` | `orders-api` | Xác định dịch vụ |
| `Environment` | `prod` | Phân biệt môi trường |
| `Owner` | `platform-team` | Xác định nhóm chịu trách nhiệm |
| `ManagedBy` | `terraform` | Nhận diện tài nguyên do IaC quản lý |
| `CostCenter` | `CC-042` | Phân bổ chi phí |
| `Lifecycle` | `temporary` | Nhận diện tài nguyên có thời hạn |
| `ExpiresAt` | `2026-12-31` | Hỗ trợ cleanup tài nguyên tạm |

Tag không phải cơ chế bảo mật và có thể bị sửa nếu quyền cho phép. Cần có policy hoặc quy trình kiểm tra để bảo đảm tài nguyên quan trọng có nhãn cần thiết.

### 6.2. Chỉ số chi phí hữu ích

| Chỉ số | Cách sử dụng |
|---|---|
| Chi phí theo service/environment | Xác định dịch vụ hoặc môi trường tăng chi phí |
| Chi phí theo resource type | Phát hiện compute, storage hoặc network bất thường |
| Chi phí tài nguyên không có owner | Tìm tài nguyên khó quy trách nhiệm |
| Chi phí tài nguyên tạm quá hạn | Phát hiện môi trường thử nghiệm chưa cleanup |
| Chi phí log và artifact | Kiểm soát retention và dung lượng lưu |
| Chi phí trên mỗi deployment hoặc workload unit | So sánh xu hướng khi có quy tắc phân bổ ổn định |

Chi phí trên mỗi deployment chỉ là chỉ số tham khảo. Một lần triển khai có thể tạo tài nguyên tồn tại nhiều tháng; không nên chia hóa đơn tháng cho số deployment mà không nêu rõ cách phân bổ. Với workload có đơn vị nghiệp vụ, có thể theo dõi chi phí trên mỗi request, transaction hoặc tenant nếu dữ liệu đo lường đáng tin cậy.

## 7. Xây dựng dashboard có thể hành động

Dashboard nên trả lời được điều gì đang chậm, điều gì đang lỗi, thay đổi nào nằm ngoài quy trình và chi phí đang tăng ở đâu.

Một dashboard cơ bản có thể chia thành bốn khu vực:

| Khu vực | Chỉ số | Cách đọc |
|---|---|---|
| Tốc độ | p50/p95 pipeline, plan, apply, queue time | Xác định giai đoạn chậm |
| Độ tin cậy | Failure rate theo stage, retry rate, rollback/recovery count | Tìm nguyên nhân và phạm vi lỗi |
| Quản trị thay đổi | Manual change episodes, drift findings, thời gian xử lý | Đánh giá mức tuân thủ quy trình |
| Chi phí | Chi phí theo service/environment, tài nguyên không owner, tài nguyên tạm quá hạn | Xác định nguồn tăng chi phí |

Nên có bộ lọc theo thời gian, module, môi trường, owner và provider. Dashboard cũng cần hiển thị số mẫu, thời điểm dữ liệu gần nhất và tình trạng thu thập telemetry. Dữ liệu audit bị trễ hoặc thiếu cần được thể hiện rõ, tránh tạo cảm giác không có thay đổi.

Không nên đưa secret, raw Terraform state hoặc toàn bộ plan JSON vào dashboard. Chỉ lưu metric và metadata cần thiết, ví dụ resource address, commit SHA, run ID, actor category và outcome.

## 8. Đặt mục tiêu vận hành và ngưỡng cảnh báo

Chỉ số chỉ hữu ích khi nhóm biết mức nào cần hành động. Có thể định nghĩa SLI/SLO nội bộ cho quy trình IaC:

| SLI | Ví dụ SLO minh họa | Cảnh báo khi |
|---|---|---|
| Plan duration p95 | Dưới 10 phút cho nhóm root module tiêu chuẩn | Vượt ngưỡng liên tục qua nhiều cửa sổ |
| Apply failure rate | Dưới 3% trong 30 ngày | Tăng đột ngột hoặc vượt ngưỡng |
| Manual change episodes | Không có thay đổi production ngoài quy trình chưa phê duyệt | Có episode mới chưa được xác nhận |
| Drift remediation time | Xử lý drift production trong thời hạn chính sách | Episode quá hạn |
| Untagged resource cost | Dưới ngưỡng ngân sách được duyệt | Chi phí không có owner tăng |
| Temporary resource expiry | Tài nguyên tạm được dọn trong thời hạn | Quá hạn hoặc không có owner |

Các ngưỡng chỉ là ví dụ. Cần lấy baseline thực tế, yêu cầu dịch vụ và mức chấp nhận rủi ro để đặt mục tiêu. Một cảnh báo p95 plan chậm có thể cần điều tra state lớn, API latency hoặc backend contention; không nên tự động tăng timeout nếu chưa biết nguyên nhân.

Với manual change production, cảnh báo theo từng episode chưa được phê duyệt thường hữu ích hơn chờ tỷ lệ tháng vượt ngưỡng. Đối với thời gian chạy và failure rate, cần dùng cửa sổ đủ lớn để tránh cảnh báo nhiễu khi số lần chạy ít.

## 9. Thu thập dữ liệu và chuẩn hóa sự kiện

Để liên kết các chỉ số, mỗi lần chạy IaC nên phát ra metadata nhất quán. Một bản ghi sự kiện có thể gồm:

```json
{
  "run_id": "run-2026-1202-0042",
  "commit_sha": "abc123...",
  "root_module": "environments/prod/orders",
  "environment": "prod",
  "owner": "orders-team",
  "trigger": "pull_request",
  "stage": "apply",
  "started_at": "2026-12-02T10:00:00Z",
  "finished_at": "2026-12-02T10:04:35Z",
  "duration_seconds": 275,
  "outcome": "success",
  "resource_create": 1,
  "resource_update": 2,
  "resource_replace": 0,
  "resource_destroy": 0,
  "failure_category": null
}
```

Đây là schema minh họa, không phải định dạng bắt buộc của một CI vendor. Không đưa token, password, secret value, state snapshot hoặc raw plan vào event. Nếu cần gắn actor, nên lưu định danh nội bộ hoặc category theo chính sách, không sao chép credential.

Một số metric có thể đặt tên như:

- `iac_pipeline_duration_seconds`
- `iac_terraform_plan_duration_seconds`
- `iac_terraform_apply_duration_seconds`
- `iac_pipeline_runs_total`
- `iac_pipeline_failures_total`
- `iac_manual_change_episodes_total`
- `iac_drift_findings_total`
- `iac_drift_remediation_duration_seconds`
- `iac_managed_resource_count`
- `iac_cloud_cost_amount`

Tên và nhãn cần nhất quán. Tránh dùng commit SHA, resource ID hoặc run ID làm label metric có cardinality cao; các giá trị này phù hợp hơn với log/event hoặc trace. Metric nên dùng label giới hạn như module, environment, stage, outcome và owner group.

## 10. Ví dụ đánh giá một tháng vận hành

Giả sử nhóm platform theo dõi một root module production trong 30 ngày:

| Chỉ số | Kết quả |
|---|---:|
| Pipeline runs đã kết thúc | 120 |
| Pipeline runs thất bại | 6 |
| Plan duration p50 | 2,5 phút |
| Plan duration p95 | 11 phút |
| Apply duration p50 | 4 phút |
| Apply duration p95 | 19 phút |
| Change episode ngoài IaC đã xác nhận | 4 |
| Resource IaC đang quản lý | 80 |
| Drift finding chưa xử lý cuối kỳ | 2 |

Tỷ lệ lỗi pipeline:

\[
\frac{6}{120}\times100\%=5\%
\]

Tỷ lệ change episode ngoài IaC trên 100 resource:

\[
\frac{4}{80}\times100=5
\]

Có thể diễn giải kết quả như sau:

- Failure rate 5% cao hơn mục tiêu minh họa 3%; cần phân loại sáu lần lỗi theo stage và nguyên nhân.
- Plan p95 11 phút trong khi p50 là 2,5 phút; cần tìm nhóm lần chạy chậm và kiểm tra state, refresh, API và lock contention.
- Có bốn change episode ngoài IaC; cần xác định thay đổi nào được phê duyệt, thay đổi nào là ngoại lệ và có drift tương ứng không.
- Hai drift finding còn mở cho thấy quy trình reconcile hoặc cập nhật mã chưa hoàn tất.
- Cần đối chiếu chi phí tài nguyên sau các lần thay đổi để tìm resource tạm hoặc resource thay thế còn tồn tại.

Không thể kết luận nguyên nhân chỉ từ các con số. Nhóm cần mở run record, audit event, plan summary và change request tương ứng trước khi quyết định hành động.

## 11. Điều tra khi thời gian chạy tăng

Khi plan hoặc apply chậm bất thường, nên đi từ dữ liệu giai đoạn đến nguyên nhân:

1. So sánh queue time và execution time để xác định chậm ở runner hay lệnh Terraform.
2. Kiểm tra init duration, provider download và module source.
3. So sánh plan duration với số resource và loại data source được refresh.
4. Kiểm tra backend lock wait và các lần chạy đồng thời.
5. Xem API latency, throttling và quota của provider.
6. Kiểm tra các resource có thao tác tạo hoặc thay thế lâu.
7. So sánh với thay đổi phiên bản Terraform/provider hoặc cấu trúc module gần đây.

Các hướng cải thiện có thể gồm cache dependency an toàn, tách state theo quyền sở hữu và vòng đời, giảm data source không cần thiết, điều chỉnh concurrency hoặc xử lý API throttling. Không tách state chỉ để làm plan nhanh hơn nếu điều đó tạo ra quá nhiều phụ thuộc và khó điều phối.

## 12. Điều tra khi tỷ lệ lỗi tăng

Khi failure rate tăng, trước hết phân loại lỗi theo stage và nguyên nhân. Ví dụ:

- Lỗi validate/test tăng sau một thay đổi module: kiểm tra input contract và consumer.
- Lỗi init tăng: kiểm tra registry, provider version, network và cache.
- Lỗi plan tăng: kiểm tra quyền đọc, API availability, state và data source.
- Lỗi apply tăng: kiểm tra quota, IAM, resource conflict, eventual consistency và thao tác thay thế.
- Lỗi post-deploy tăng: kiểm tra ứng dụng, DNS, secret, network path và health check.

Nên theo dõi retry rate và thời gian từ lần lỗi đầu đến lần thành công. Retry thành công không làm mất dấu lỗi ban đầu; nó chỉ cho thấy hệ thống đã phục hồi sau một hoặc nhiều lần thử.

Với lỗi production, cần liên kết run với incident ID, người điều phối và hành động khắc phục. Không dùng việc chạy lại liên tục như cách che failure rate.

## 13. Điều tra khi thay đổi thủ công tăng

Nếu số change episode ngoài IaC tăng, cần xác định đó là dấu hiệu của quy trình chưa thuận tiện, thiếu quyền tự phục vụ, thiếu automation hay vấn đề kiểm soát.

Có thể phân tích theo:

- Actor category và nhóm sở hữu.
- Resource type và môi trường.
- Loại thuộc tính bị thay đổi.
- Có change request hoặc incident liên quan không.
- Thời gian từ thay đổi đến khi được phát hiện.
- Thời gian từ phát hiện đến khi reconcile.
- Số lần cùng một tài nguyên bị chỉnh thủ công lặp lại.

Nếu nhiều thay đổi thủ công là ngoại lệ khẩn cấp, có thể runbook hoặc pipeline chưa đáp ứng nhu cầu vận hành. Nếu thay đổi không có phê duyệt tập trung ở một nhóm tài nguyên nhạy cảm, cần xem lại IAM, audit alert và quy trình break-glass.

Mục tiêu không phải làm cho mọi thay đổi thủ công biến mất bằng cách cấm thao tác trong mọi tình huống. Mục tiêu là bảo đảm thay đổi có owner, lý do, audit trail và được phản ánh lại vào mã hoặc được hoàn nguyên theo thời hạn.

## 14. Gắn chỉ số với hành động cải tiến

Một chỉ số nên dẫn đến hành động có thể kiểm chứng:

| Quan sát | Câu hỏi điều tra | Hành động có thể thực hiện |
|---|---|---|
| Plan p95 tăng | State lớn, lock wait hay API chậm? | Phân tích giai đoạn, tối ưu dependency hoặc điều chỉnh phân vùng |
| Apply failure tăng | Lỗi quota, IAM hay resource conflict? | Sửa policy, quota request hoặc thứ tự triển khai |
| Retry rate cao | Vì sao lần đầu thường thất bại? | Loại bỏ nguyên nhân gốc thay vì tăng retry vô hạn |
| Manual change tăng | Nhóm nào và tài nguyên nào thường bị chỉnh? | Cải thiện self-service, pipeline hoặc quyền |
| Drift tồn tại lâu | Thiếu owner, approval hay quy trình reconcile? | Gắn owner, deadline và cảnh báo quá hạn |
| Chi phí tăng sau deployment | Resource nào tăng và có được mong đợi? | Kiểm tra sizing, autoscaling, tag và cleanup |
| Tài nguyên tạm quá hạn | Cleanup job hoặc expiry metadata thiếu? | Thêm TTL/ExpiresAt và kiểm tra cleanup |

Sau khi thực hiện cải tiến, tiếp tục đo cùng định nghĩa và cửa sổ thời gian để biết kết quả có thay đổi hay không. Không đổi cách tính giữa kỳ chỉ để làm chỉ số trông tốt hơn.

## 15. Những lỗi thường gặp khi xây dựng observability cho IaC

- **Chỉ đo tổng thời gian pipeline:** không biết chậm ở queue, plan, approval hay apply.
- **Chỉ dùng giá trị trung bình:** bỏ qua những lần chạy rất chậm ở p95/p99.
- **Đếm exit code 2 của plan là lỗi:** nhầm plan có thay đổi với lệnh thất bại.
- **Không định nghĩa mẫu số failure rate:** các nhóm tính tỷ lệ theo cách khác nhau.
- **Đếm mọi audit API event là một thay đổi thủ công:** phóng đại số thao tác logic.
- **Coi mọi API event ngoài Terraform là do con người:** bỏ qua controller, autoscaling và dịch vụ cloud.
- **Chỉ dùng Terraform plan để tìm manual change:** không có audit trail về actor và thời điểm.
- **Gộp thay đổi đã phê duyệt với thay đổi trái quy trình:** làm sai ý nghĩa chỉ số quản trị.
- **Không gắn tag/owner:** khó phân bổ chi phí và giao trách nhiệm.
- **Đưa resource ID hoặc commit SHA vào metric label:** tạo cardinality cao và làm hệ thống metric khó vận hành.
- **Đưa plan/state hoặc secret vào dashboard:** tạo thêm nơi lưu dữ liệu nhạy cảm.
- **Đặt ngưỡng cảnh báo tùy ý:** cảnh báo nhiễu hoặc bỏ sót vấn đề thực tế.
- **Chỉ thu thập mà không có owner:** số liệu tồn tại nhưng không dẫn đến hành động.

## 16. Checklist thiết lập theo dõi

Trước khi đưa dashboard và cảnh báo vào vận hành, nhóm có thể xác nhận:

- [ ] Định nghĩa thời gian bắt đầu/kết thúc cho pipeline, plan, apply và approval.
- [ ] Queue time được tách khỏi execution time.
- [ ] Có p50/p95 và số lượng mẫu theo module, môi trường và stage.
- [ ] Failure rate có mẫu số và quy tắc xử lý retry/cancel rõ ràng.
- [ ] Lỗi được phân loại theo stage và nguyên nhân.
- [ ] Exit code 0/1/2 của `terraform plan -detailed-exitcode` được diễn giải đúng.
- [ ] Audit log được bật và giữ đủ thông tin actor, resource, action và timestamp.
- [ ] Thay đổi ngoài IaC được gom thành change episode theo quy tắc nhất quán.
- [ ] Thay đổi của controller và dịch vụ cloud được phân loại riêng.
- [ ] Drift finding được gắn owner, trạng thái và thời gian xử lý.
- [ ] Resource có tag/label cho service, environment, owner và cost center.
- [ ] Dashboard không chứa secret, state hoặc raw plan.
- [ ] Metric label có cardinality được kiểm soát.
- [ ] Ngưỡng cảnh báo dựa trên baseline và mức rủi ro.
- [ ] Mỗi cảnh báo có owner và hướng dẫn điều tra.

## Kết luận

Đánh giá thời gian chạy, tỷ lệ lỗi và mức thay đổi thủ công giúp nhóm hiểu chất lượng vận hành của quy trình IaC bằng dữ liệu có thể kiểm chứng. Hãy tách thời gian theo từng stage và theo dõi percentile; định nghĩa failure rate với mẫu số rõ ràng và phân loại nguyên nhân; kết hợp audit log, inventory và Terraform plan để nhận diện thay đổi ngoài quy trình. Khi gắn các chỉ số với owner, tag chi phí, drift remediation và hành động cải tiến, nhóm có thể rút ngắn thời gian triển khai, giảm lỗi lặp lại, kiểm soát thay đổi và hạn chế chi phí tài nguyên không được quản lý.
