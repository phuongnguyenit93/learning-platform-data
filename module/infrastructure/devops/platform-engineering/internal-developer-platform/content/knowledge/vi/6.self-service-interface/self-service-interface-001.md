# Lựa chọn portal, CLI, API và luồng qua Git theo hành trình người dùng

## 1. Vấn đề thiết kế: một nền tảng, nhiều cách tương tác

Một **Internal Developer Platform (IDP)** là sản phẩm nội bộ giúp đội phát triển tự khám phá dịch vụ, khởi tạo ứng dụng từ template, yêu cầu tài nguyên, triển khai và vận hành theo các lộ trình chuẩn (*golden paths*). Khi thiết kế **giao diện tự phục vụ**, câu hỏi không chỉ là "cần xây portal hay CLI?" mà là: **ở thời điểm này trong hành trình, người dùng cần tương tác như thế nào để hoàn thành công việc nhanh, an toàn và có thể kiểm chứng?**

Một lập trình viên mới vào đội có thể muốn chọn template trong giao diện trực quan. Người đã quen nền tảng muốn tạo môi trường bằng một lệnh CLI. Một pipeline cần gọi API tự động. Một thay đổi cấu hình production cần được xem xét bằng pull request (PR) và đồng bộ qua Git. Cả bốn trường hợp đều phải sử dụng cùng danh mục dịch vụ, mô hình tài nguyên, phân quyền, chính sách và trạng thái xử lý.

**Nguyên tắc cốt lõi:** portal, CLI, API và Git là những **kênh tương tác** với cùng một năng lực nền tảng, không phải bốn hệ thống riêng có quy tắc khác nhau. Một hành động có thể bắt đầu ở kênh này và tiếp tục ở kênh khác mà không mất ngữ cảnh.

Sau bài học, người đọc có thể:

1. Phân biệt khả năng, giới hạn và trường hợp sử dụng của bốn kênh tự phục vụ.
2. Chọn giao diện dựa trên hành trình người dùng, mức lặp lại, nhu cầu tự động hóa và mức kiểm soát thay đổi.
3. Thiết kế một hợp đồng yêu cầu thống nhất cho portal, CLI, API và Git.
4. Tổ chức luồng phê duyệt, GitOps, bảo vệ chính sách và phản hồi tiến độ rõ ràng.
5. Đánh giá trải nghiệm nhà phát triển bằng các chỉ số gắn với kết quả thực tế.

## 2. Hiểu đúng vai trò của từng kênh

| Kênh | Trải nghiệm nổi bật | Phù hợp nhất khi | Rủi ro thiết kế thường gặp |
| --- | --- | --- | --- |
| **Portal** | Khám phá service catalog, đọc hướng dẫn, chọn template, nhập thông tin có kiểm tra và theo dõi tiến trình | Người dùng mới, tác vụ không thường xuyên, quy trình nhiều lựa chọn hoặc cần giải thích | Biểu mẫu quá dài, không có trạng thái sau khi bấm gửi, phải thao tác thủ công qua nhiều màn hình |
| **CLI** | Tương tác nhanh trong terminal, có thể ghép lệnh và dùng lại trong script | Lập trình viên thao tác lặp lại, cần phản hồi nhanh, thích làm việc trong IDE/terminal | Cú pháp khó nhớ, kết quả khó phân tích, CLI chỉ hỗ trợ tính năng riêng không có trên portal/API |
| **API** | Hợp đồng máy đọc được, tích hợp với CI/CD, bot và hệ thống nội bộ | Tự động hóa, tích hợp quy trình, tạo nhiều yêu cầu, kiểm tra trạng thái qua chương trình | API thiếu idempotency, khó quản lý phiên bản, phân quyền yếu hoặc thao tác bất đồng bộ mà không theo dõi được |
| **Git + PR** | Mô tả trạng thái mong muốn, diff, review, lịch sử, kiểm tra trước merge và hoàn nguyên bằng commit | Thay đổi cấu hình tồn tại lâu dài, khai báo hạ tầng, chính sách hoặc deployment cần review | Cấu hình tản mạn, PR thiếu giải thích tác động, có hai nguồn sự thật, merge xong không thấy kết quả triển khai |

Không có thứ hạng chung kiểu "portal tốt hơn CLI". Lựa chọn đúng phụ thuộc **ngữ cảnh công việc**:

- **Khám phá và học cách dùng nền tảng:** portal giúp thấy các khả năng được hỗ trợ, chủ sở hữu và tài liệu.
- **Thao tác nhanh, lặp lại:** CLI giúp giảm số bước, dễ lưu lại câu lệnh.
- **Hệ thống gọi hệ thống:** API phù hợp với tích hợp có xác thực và xử lý lỗi rõ ràng.
- **Thay đổi khai báo cần kiểm tra, lưu lịch sử:** Git + PR cho phép review và đồng bộ trạng thái.
- **Chuỗi công việc kết hợp:** portal có thể tạo PR; CLI có thể gọi API; API có thể tạo yêu cầu trong Git; Git controller có thể phản hồi trạng thái về portal.

### Cây quyết định đơn giản

~~~mermaid
flowchart TD
    A["Người dùng cần thực hiện một tác vụ"] --> B{"Thay đổi cấu hình dài hạn cần review?"}
    B -- "Có" --> G["Git + PR"]
    B -- "Không" --> C{"Do hệ thống khác gọi tự động?"}
    C -- "Có" --> D["API"]
    C -- "Không" --> E{"Tác vụ lặp lại hoặc đang ở terminal?"}
    E -- "Có" --> F["CLI"]
    E -- "Không" --> P["Portal"]
    G --> H["Xác thực, policy, điều phối và trạng thái chung"]
    D --> H
    F --> H
    P --> H
~~~

Cây trên là **điểm bắt đầu để chọn mặc định**, không phải quy định cứng. Một tổ chức có thể yêu cầu thay đổi tài nguyên production qua Git dù yêu cầu được khởi tạo từ portal. Ngược lại, xem log hay tạo môi trường thử nghiệm ngắn hạn thường không cần PR.

## 3. Bắt đầu từ hành trình người dùng, không bắt đầu từ công nghệ UI

Trước khi xây giao diện, mô tả *job to be done*: ai cần đạt kết quả gì, trong tình huống nào, với quyền nào, và cần biết điều gì khi hệ thống hoàn thành hoặc thất bại.

| Giai đoạn hành trình | Câu hỏi của người dùng | Lối vào gợi ý | Kết quả quan sát được |
| --- | --- | --- | --- |
| **Khám phá** | "Đã có dịch vụ này chưa? Ai sở hữu? Template nào được hỗ trợ?" | Portal + service catalog; API tìm kiếm cho tích hợp | Tìm được dịch vụ, owner, tài liệu và mức hỗ trợ |
| **Khởi tạo dịch vụ** | "Làm sao tạo một service đúng chuẩn?" | Portal + template cho lần đầu; CLI cho lần sau | Repository, cấu hình pipeline, metadata và hướng dẫn bước tiếp theo |
| **Cấp tài nguyên** | "Làm sao xin database, queue hoặc môi trường?" | Portal/CLI cho yêu cầu; Git + PR nếu trạng thái dài hạn cần review | Resource request hợp lệ, mã theo dõi và thông tin quota |
| **Triển khai** | "Làm sao đưa phiên bản này lên dev/staging/production?" | CLI cho thao tác dev; Git + PR hoặc pipeline API cho luồng có kiểm soát | Commit/version được triển khai, môi trường và trạng thái rollout |
| **Quan sát, xử lý sự cố** | "Ứng dụng đang lỗi ở đâu, tôi xem log/trace thế nào?" | Portal từ service catalog; CLI cho truy vấn nhanh; API cho tự động hóa | Dashboard, logs, traces, runbook, người chịu trách nhiệm |
| **Thay đổi và ngừng sử dụng** | "Làm sao tăng tài nguyên hoặc thu hồi service an toàn?" | Git + PR cho thay đổi bền vững; portal cho quy trình có hướng dẫn | Diff, đánh giá tác động, audit và xác nhận dọn dẹp |

### Bốn nhóm người dùng điển hình

**Lập trình viên mới:** ưu tiên khả năng khám phá, lời giải thích ngắn, giá trị mặc định an toàn, template đã được kiểm chứng và ví dụ chạy được. Portal nên dẫn đường tới CLI/API tương đương để người dùng tiến dần sang thao tác thành thạo.

**Lập trình viên giàu kinh nghiệm:** ưu tiên tốc độ, khả năng lặp lại, kiểm tra trước khi áp dụng và trạng thái dễ đọc. CLI và file khai báo giúp họ thực hiện cùng tác vụ nhất quán.

**Nhân viên vận hành hoặc chủ sở hữu dịch vụ:** ưu tiên lịch sử thay đổi, phân quyền, cảnh báo, quota, drift và phục hồi. Git + PR và portal theo dõi trạng thái thường cùng xuất hiện.

**Automation/CI/CD:** ưu tiên API ổn định, token ngắn hạn, idempotency, giới hạn tốc độ, thông báo thất bại có cấu trúc và khả năng truy vết.

Ví dụ: một developer lần đầu tạo dịch vụ qua portal, sau đó lưu file yêu cầu và dùng CLI để tạo môi trường dev; khi thay đổi cấu hình production, cùng người đó tạo PR. Nền tảng phải nhận ra đây là **cùng một service, cùng owner, cùng policy**.

## 4. Hợp đồng thống nhất: điểm tựa để bốn kênh không bị phân mảnh

Thiết kế trước **mô hình domain và hợp đồng yêu cầu**, rồi mới xây từng giao diện. Ví dụ minh họa dưới đây mô tả một yêu cầu khởi tạo dịch vụ. Tên resource, command, endpoint và tên miền đều là **giả định để giải thích thiết kế**, không phải API của một IDP cụ thể.

~~~yaml
apiVersion: idp.example.internal/v1
kind: ServiceRequest
metadata:
  name: orders-api
  namespace: team-commerce
spec:
  template: rest-api
  owner: team-commerce
  environment: dev
  runtime: container
  resources:
    cpu: "500m"
    memory: "512Mi"
  deployment:
    delivery: gitops
~~~

Dù người dùng gửi mẫu dữ liệu qua kênh nào, nền tảng cần bảo đảm:

1. **Định danh duy nhất:** namespace/team, service ID, owner và môi trường có quy ước nhất quán.
2. **Hợp đồng có phiên bản:** yêu cầu hợp lệ theo schema; thay đổi phá vỡ tương thích có lộ trình chuyển đổi.
3. **Giá trị mặc định minh bạch:** template có phiên bản, giới hạn CPU/memory, logging, observability, bảo mật và pipeline mặc định được thể hiện hoặc tra cứu được.
4. **Kiểm tra giống nhau:** các quy tắc quota, quyền, tên hợp lệ, dependency và vùng triển khai được thực thi ở backend, kể cả khi portal đã kiểm tra trước.
5. **Kết quả có thể truy vết:** mọi yêu cầu nhận một request/operation ID, mã tương quan (*correlation ID*), người/tác nhân gửi, trạng thái và liên kết tới tài nguyên được tạo.
6. **Thay đổi có thể kiểm chứng:** người dùng xem được bản xem trước (*plan/diff*), tác động, chi phí ước tính nếu khả dụng và cách phục hồi.
7. **Sở hữu vòng đời rõ ràng:** ai vận hành, ai được sửa, cách thay đổi, thời hạn sử dụng và đường dọn dẹp.

Với một service do Git quản lý, bản khai báo trong Git có thể là **nguồn sự thật cho trạng thái mong muốn**; trạng thái thực tế nằm ở các hệ thống triển khai/hạ tầng. Portal và CLI vẫn được quyền đọc trạng thái thực, nhưng thay đổi trạng thái mong muốn cần đi qua quy trình Git tương ứng. Không cho phép một thao tác API bí mật ghi đè cấu hình mà reconciler sẽ lập tức đưa về giá trị trong Git.

### Kiến trúc tham chiếu

~~~mermaid
flowchart TD
    subgraph Entry["Kênh tự phục vụ"]
      Portal["Portal / Service Catalog"]
      CLI["CLI"]
      Client["API Client / CI"]
      Git["Git + Pull Request"]
    end
    Portal --> Core["Platform API / Request Controller"]
    CLI --> Core
    Client --> Core
    Git --> Checks["CI: schema, policy, review"]
    Checks --> Reconcile["GitOps reconciler"]
    Reconcile --> Core
    Core --> Identity["Identity + authorization"]
    Core --> Policy["Policy + quotas + approvals"]
    Core --> Workflow["Workflow / provisioning / deployment"]
    Workflow --> Infra["Cloud, cluster, repo, CI/CD"]
    Workflow --> State["Operation status + audit + events"]
    State --> Portal
    State --> CLI
    State --> Client
    State --> Git
~~~

Sơ đồ là cách tổ chức **logic**; không bắt buộc triển khai thành đúng số lượng service như trên. Điều quan trọng là mọi đường vào đều được xác thực, áp dụng policy và có thông tin trạng thái trả về. Các bước kiểm tra trong PR hỗ trợ phản hồi sớm; backend/controller vẫn phải tự thực thi chính sách, vì không được tin rằng mọi yêu cầu đều bắt nguồn từ PR.

## 5. Thiết kế trải nghiệm portal

Portal có giá trị cao khi người dùng chưa biết tên tài nguyên hoặc không chắc phải làm gì tiếp theo. Với một yêu cầu tạo dịch vụ, luồng thuận tiện thường là:

1. **Tìm trong catalog** để tránh tạo trùng; xem owner, mức hỗ trợ, liên kết source code, runbook, môi trường và trạng thái vòng đời.
2. **Chọn lộ trình chuẩn** phù hợp, chẳng hạn REST API, worker hoặc event consumer; giải thích khi nào nên chọn mỗi template.
3. **Điền biểu mẫu vừa đủ:** tên, team, môi trường và thông số thật sự cần quyết định. Tự điền thông tin từ danh tính hiện tại, nhưng để người dùng xác nhận nếu cần.
4. **Xem trước:** tên tài nguyên, repository dự kiến, runtime, chi phí ước tính, quyền truy cập, policy bị ảnh hưởng và khả năng phát sinh phê duyệt.
5. **Gửi yêu cầu một lần:** hiển thị request ID và diễn tiến theo thời gian, kể cả khi chuyển trang.
6. **Đi tới kết quả:** liên kết repository, pipeline, dashboard, service catalog entry, tài liệu onboarding, PR (nếu có) và cách nhận hỗ trợ.

Portal nên hỗ trợ **deep link** tới dịch vụ/môi trường/yêu cầu cụ thể, tìm kiếm theo owner và phân quyền, giải thích thông báo lỗi ngay tại trường nhập, lưu ngữ cảnh khi yêu cầu thất bại và tránh nút "Thành công" trước khi nền tảng thật sự hoàn tất.

Các tác vụ kéo dài cần có trang trạng thái. Ví dụ, "Đã tiếp nhận" khác với "Đã tạo database và sẵn sàng kết nối". Nếu yêu cầu cần review, portal nên hiển thị ai/nhóm nào đang chờ phê duyệt và liên kết tới PR, thay vì khiến người dùng nghĩ tác vụ đã hoàn tất.

Với tác vụ thường lặp lại, portal có thể hiển thị **lệnh CLI tương đương** hoặc cho tải bản khai báo yêu cầu. Đây là cách giúp người dùng học dần một workflow tái sử dụng được.

## 6. Thiết kế CLI: lặp lại được, dễ dự đoán

Một CLI tốt phải có cấu trúc động từ–đối tượng nhất quán, hỗ trợ xem trợ giúp tại chỗ, kiểm tra trước khi ghi, chế độ máy đọc được và mã thoát đáng tin cậy.

~~~bash
# Các lệnh minh họa, không đại diện cho một CLI có thật
idp catalog search --query "rest api"
idp templates describe rest-api
idp services plan --file service-request.yaml
idp services create --file service-request.yaml
idp operations get op-123 --output json
idp services describe orders-api --team team-commerce
~~~

**Đặc điểm nên có:**

- **Plan/dry-run:** kiểm tra input và hiển thị những gì dự kiến sẽ thay đổi; nói rõ nếu có thông tin không thể xác định trước khi thực thi.
- **Đầu ra con người và máy đọc được:** mặc định dễ đọc trên terminal, hỗ trợ JSON cho scripts; giữ ổn định tên field.
- **Lỗi có hướng giải quyết:** ví dụ "quota môi trường dev đã hết; giảm CPU hoặc đề nghị tăng quota", kèm request ID.
- **Không phụ thuộc tương tác khi chạy CI:** cờ xác nhận rõ ràng; đầu ra và exit code phục vụ automation.
- **Bảo mật token:** dùng đăng nhập phù hợp cho người dùng, credential ngắn hạn hoặc danh tính workload cho CI; tránh in token và secret trong log.
- **Tương thích phiên bản:** CLI tự nhận diện hợp đồng API và thông báo rõ khi cần cập nhật.

CLI không nên tự cấp quyền đặc biệt hoặc tạo tài nguyên theo đường tắt. Cùng yêu cầu trong ví dụ ở mục 4 phải chịu đúng validation, quota, audit và approval như khi gửi qua portal.

## 7. Thiết kế API: lớp năng lực dùng chung

API thích hợp khi có pipeline, bot, hệ thống quản lý yêu cầu hoặc công cụ khác cần gọi IDP. Một API tự phục vụ thường cần các khả năng: **khám phá**, **gửi yêu cầu**, **xem trước thay đổi**, **truy vấn tiến trình**, **hủy khi được phép** và **truy xuất đối tượng đã tạo**.

Ví dụ dạng HTTP:

~~~http
POST /v1/service-requests
Authorization: Bearer <access-token>
Idempotency-Key: team-commerce-orders-api-dev-001
Content-Type: application/json

{
  "name": "orders-api",
  "team": "team-commerce",
  "template": "rest-api",
  "environment": "dev",
  "resources": {"cpu": "500m", "memory": "512Mi"}
}
~~~

Nếu tạo tài nguyên mất thời gian, không nên giữ kết nối HTTP cho đến khi xong. Phản hồi minh họa:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-123
Content-Type: application/json

{
  "operationId": "op-123",
  "status": "QUEUED",
  "serviceId": "team-commerce/orders-api"
}
~~~

Khách gọi truy vấn `GET /v1/operations/op-123` hoặc nhận sự kiện/webhook có xác thực nếu nền tảng hỗ trợ. Trạng thái cần tách **yêu cầu đã được chấp nhận** khỏi **tài nguyên đã sẵn sàng**.

Một hợp đồng API đáng tin cần xác định:

| Tình huống | Hành vi kỳ vọng |
| --- | --- |
| Gửi lại do timeout mạng | Idempotency key giúp tránh tạo trùng cho cùng một yêu cầu trong thời gian hiệu lực đã công bố |
| Input không hợp lệ | Phản hồi lỗi có mã, trường bị lỗi, mô tả và cách sửa; không tạo tài nguyên |
| Không đủ quyền | Từ chối ở backend theo danh tính và phạm vi thực tế |
| Xung đột tên/phiên bản | Trả xung đột có ngữ cảnh để người dùng biết cần đổi tên hay đọc lại phiên bản |
| Hệ thống quá tải | Giới hạn tốc độ và thông tin retry phù hợp; client dùng backoff |
| Workflow thất bại một phần | Trạng thái FAILED/PARTIAL, bước thất bại, resource đã tạo và hướng rollback/cleanup |
| Tác vụ kéo dài | Operation ID, trạng thái bền vững, khả năng tra cứu từ portal/CLI và nhật ký audit |

Danh tính của người gọi là một phần của mô hình bảo mật: người dùng đăng nhập qua cơ chế phù hợp; workload dùng danh tính riêng với quyền tối thiểu. API không được cho phép bỏ qua các bước kiểm tra chỉ vì yêu cầu đến từ "hệ thống nội bộ".

## 8. Git + PR: phù hợp cho thay đổi khai báo cần review

Luồng qua Git đặc biệt hữu ích khi tài nguyên có **trạng thái mong muốn được lưu lâu dài** và thay đổi cần đánh giá. Nó phù hợp với cấu hình deployment, quota khai báo, cấu hình mạng, policy và các tham số hạ tầng đã được chuẩn hóa.

Ví dụ cấu trúc một repository khai báo (minh họa):

~~~text
platform-config/
  services/
    team-commerce/
      orders-api/
        dev.yaml
        production.yaml
~~~

Một hành trình Git hợp lý:

1. Người dùng sửa manifest hoặc tạo yêu cầu từ portal/CLI để hệ thống sinh branch + PR.
2. CI kiểm tra schema, policy, reference, quota, tên tài nguyên và hiển thị **plan/diff** có ý nghĩa.
3. Code owner hoặc nhóm có thẩm quyền review dựa trên mức rủi ro; branch protection áp dụng với thay đổi cần kiểm soát.
4. Sau merge, reconciler đọc commit mong muốn và thực hiện thay đổi idempotent.
5. PR/commit liên kết tới operation ID, trạng thái đồng bộ và tài nguyên thực tế; người dùng quan sát được lỗi sau merge.
6. Khi cần hoàn nguyên cấu hình, thay đổi Git theo quy trình được quy định, thường là revert commit rồi để reconciler đồng bộ.

**Phân biệt ba khái niệm:** PR được merge nghĩa là **thay đổi khai báo đã được chấp nhận**; reconciler chạy thành công nghĩa là **trạng thái mong muốn đã được áp dụng**; kiểm tra sức khỏe đạt nghĩa là **dịch vụ thực sự sẵn sàng**. Trộn ba trạng thái này sẽ dẫn tới thông báo thành công sai.

Một mô hình GitOps cần định nghĩa ai sở hữu từng loại field. Chẳng hạn:

| Loại dữ liệu | Nguồn sự thật đề xuất | Cách thay đổi |
| --- | --- | --- |
| Template, owner, thuộc tính dịch vụ | Service catalog/metadata có quy ước đồng bộ | Portal/CLI/API tạo hoặc cập nhật metadata, có lịch sử |
| Cấu hình production khai báo qua Git | Manifest đã được merge trong repository quản lý | PR + review + reconciler |
| Trạng thái chạy hiện tại, độ khỏe, logs | Hệ thống triển khai/observability | Đọc qua portal, CLI hoặc API |
| Trạng thái yêu cầu và phê duyệt | Workflow engine/audit store | Cập nhật bởi workflow; hiển thị nhất quán trên các kênh |
| Secret | Kho bí mật được quản lý | Tạo và tham chiếu bằng cơ chế bảo mật, không commit giá trị bí mật vào Git |

Nếu người dùng thay đổi file do reconciler quản lý bằng thao tác trực tiếp trên cluster, hệ thống cần có chính sách rõ: từ chối, cảnh báo hoặc đồng bộ lại. Không để portal hứa "đã lưu" trong khi GitOps ngay lập tức đảo ngược thay đổi.

Luồng Git cũng không phải giải pháp cho mọi việc. Xem metrics, restart dịch vụ theo quyền cho phép, yêu cầu preview environment có TTL hoặc truy vấn trạng thái có thể cần API/CLI trực tiếp với audit phù hợp.

## 9. Ba hành trình đầu cuối

### Hành trình A — Developer mới tạo một dịch vụ chuẩn

**Bối cảnh:** một nhóm phát triển muốn tạo dịch vụ REST đầu tiên, chưa biết quy ước repository và pipeline.

1. Mở portal, tìm service catalog để kiểm tra chưa có service tương tự.
2. Chọn template REST API được tổ chức hỗ trợ, xem mô tả các thành phần sẽ được tạo.
3. Nhập tên, owner và môi trường dev; nhận giá trị mặc định phù hợp.
4. Xem preview của repository, pipeline, quyền, hạn mức; sửa dữ liệu nếu validation thất bại.
5. Xác nhận yêu cầu; nhận operation ID và trang trạng thái.
6. Backend tạo repository, cấu hình pipeline và khai báo triển khai; nếu cấu hình được quản lý bằng Git, hệ thống có thể tạo PR để được review.
7. Chỉ khi những bước cần thiết hoàn tất mới chuyển sang READY; portal hiện liên kết repository, lần build đầu, dashboard, runbook và hướng dẫn deploy.
8. Sau lần đầu, developer tải manifest hoặc sao chép lệnh CLI tương đương để tự thao tác.

**Giá trị của portal:** giảm nhu cầu biết trước hệ thống hạ tầng, giúp người dùng nhìn thấy golden path và kết quả.

### Hành trình B — Developer thành thạo tạo môi trường thử nghiệm

**Bối cảnh:** cần môi trường tạm để kiểm tra một nhánh tính năng, có quota và thời hạn tự thu hồi.

~~~bash
# Ví dụ cú pháp giả định
idp environments plan --service orders-api --source feature/cart --ttl 24h
idp environments create --service orders-api --source feature/cart --ttl 24h
idp environments list --service orders-api --output json
~~~

1. CLI xác định danh tính developer và quyền trên service.
2. Lệnh plan trả về tài nguyên dự kiến, quota/TTL, chi phí ước tính nếu hệ thống hỗ trợ.
3. Lệnh create gửi yêu cầu qua API chung với idempotency key.
4. Developer nhận operation ID, theo dõi trạng thái và URL môi trường khi READY.
5. Khi hết TTL hoặc người dùng chủ động xóa, workflow dọn tài nguyên và ghi audit.

**Giá trị của CLI:** tác vụ có thể lặp lại và tích hợp vào nhịp làm việc trong terminal, trong khi policy, chi phí và dọn dẹp vẫn do nền tảng quản lý.

### Hành trình C — Pipeline tự tạo preview và thông báo kết quả

**Bối cảnh:** CI muốn tạo môi trường preview theo PR của ứng dụng.

1. Pipeline dùng workload identity với quyền chỉ tạo preview cho repository/team đã được gán.
2. Pipeline gửi API request chứa PR ID, commit SHA, TTL và idempotency key ổn định cho cùng lần triển khai.
3. API trả operation ID; pipeline poll hoặc nhận webhook có xác thực.
4. Khi READY, bot cập nhật URL preview lên PR của ứng dụng; khi FAILED, hiển thị mã lỗi, request ID và liên kết tới log tương ứng.
5. Khi PR đóng, hệ thống gửi yêu cầu teardown; nền tảng cũng có cơ chế thu hồi qua TTL để tránh tài nguyên bị bỏ quên.

**Giá trị của API:** kết nối hệ thống với hệ thống và xử lý retry tốt mà không cần thao tác bằng tay.

### Hành trình D — Điều chỉnh production qua Git + PR

**Bối cảnh:** đội muốn tăng memory cho service production.

1. Người dùng sửa manifest production, tạo PR và xem diff thay đổi.
2. CI kiểm tra schema, policy, quota và ước lượng ảnh hưởng.
3. Reviewer có thẩm quyền chấp thuận; policy có thể yêu cầu phê duyệt bổ sung theo mức rủi ro.
4. Merge tạo sự kiện để reconciler áp dụng cấu hình, sau đó deployment kiểm tra rollout và health.
5. Portal hiển thị "đang triển khai" cho đến khi thực sự đạt tiêu chí READY; nếu lỗi, liên kết operation, cảnh báo và quy trình rollback.

**Giá trị của Git:** thay đổi có lịch sử, có review, tái hiện được và có đường hoàn nguyên rõ ràng.

## 10. Kiểm soát an toàn nhưng vẫn tự phục vụ

"Tự phục vụ" không đồng nghĩa "không kiểm soát". Nền tảng tốt giảm sự can thiệp thủ công bằng **đường mặc định an toàn** và tự động hóa chính sách.

| Điểm kiểm soát | Câu hỏi cần trả lời | Cách thể hiện cho người dùng |
| --- | --- | --- |
| Xác thực | Ai đang thực hiện? Tài khoản con người hay workload? | Danh tính rõ ràng; đăng nhập và làm mới phiên hợp lý |
| Phân quyền | Có quyền tạo/sửa/xóa resource của team và môi trường này không? | Biết lý do bị từ chối và cách xin quyền |
| Policy-as-code | Template, vùng triển khai, network, tag, encryption có tuân chuẩn? | Validation sớm; thông điệp chỉ rõ rule và cách sửa |
| Quota và ngân sách | Dung lượng và chi phí có trong giới hạn? | Preview quota/chi phí; yêu cầu nâng hạn mức theo quy trình |
| Approval theo rủi ro | Khi nào cần review của owner/security/ops? | Hiện người/nhóm chờ, trạng thái và thời điểm cập nhật |
| Bảo vệ bí mật | Secret đi vào đâu, ai đọc được? | Tham chiếu secret store; tránh giá trị bí mật trong form log, CLI, Git |
| Audit và phục hồi | Ai yêu cầu, điều gì thay đổi, khôi phục thế nào? | Operation ID, commit/PR, nhật ký, liên kết rollback |
| Vòng đời và dọn dẹp | Resource có còn owner, TTL hay được dùng không? | Cảnh báo trước khi hết hạn; workflow thu hồi có kiểm tra |

**Thiết kế kiểm soát theo mức rủi ro.** Ví dụ tạo service dev theo golden path nằm trong quota có thể tự động hoàn tất. Tăng quyền truy cập dữ liệu nhạy cảm hoặc thay đổi production quan trọng có thể cần review và phê duyệt. Nếu mọi yêu cầu đều cần ticket thủ công, nền tảng chưa tạo được trải nghiệm tự phục vụ đúng nghĩa.

Mọi kênh phải thực thi quyền ở backend. Kiểm tra nút bị ẩn trên portal không đủ; một lệnh CLI hoặc API request trực tiếp cũng phải bị từ chối nếu thiếu quyền.

## 11. Trạng thái, lỗi và khả năng phục hồi là một phần của giao diện

Nhiều tác vụ provisioning và deployment là **bất đồng bộ**. Một vòng đời tham chiếu:

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VALIDATING
    VALIDATING --> REJECTED: Không hợp lệ / không đủ quyền
    VALIDATING --> WAITING_APPROVAL: Cần review
    VALIDATING --> QUEUED: Không cần review
    WAITING_APPROVAL --> QUEUED: Được chấp thuận
    WAITING_APPROVAL --> REJECTED: Bị từ chối
    QUEUED --> RUNNING
    RUNNING --> READY: Hoàn tất và kiểm tra đạt
    RUNNING --> FAILED: Lỗi triển khai / cấp tài nguyên
    FAILED --> RUNNING: Retry được phép
    READY --> [*]
    REJECTED --> [*]
~~~

Trong hệ thống thực, có thể cần thêm trạng thái CANCELLING, CANCELLED, ROLLING_BACK hoặc PARTIAL. Tên trạng thái và điều kiện chuyển trạng thái phải được công bố trong hợp đồng; ví dụ này chỉ cho thấy những mốc cơ bản.

**Một lỗi tốt phải trả lời ba điều:** chuyện gì xảy ra, vì sao có thể xảy ra, người dùng nên làm gì tiếp theo. Ví dụ:

> Không thể cấp database cho team-commerce vì quota storage của môi trường dev đã đạt giới hạn. Bạn có thể giảm dung lượng yêu cầu hoặc gửi đề nghị tăng quota. Mã yêu cầu: op-123.

Cùng thông tin đó nên hiển thị dưới dạng thông báo trên portal, văn bản + exit code trong CLI, mã lỗi có cấu trúc qua API và status check/comment trong PR Git. Các kênh không cần hiển thị giống nhau, nhưng phải đồng thuận về nguyên nhân và trạng thái cuối.

Đối với workflow nhiều bước, thiết kế cần xác định **bước nào có thể retry an toàn**, cách tránh cấp trùng khi request được gửi lại, cách bù trừ tài nguyên đã tạo một phần, khi nào cần can thiệp thủ công và ai chịu trách nhiệm. Không xóa dấu vết lỗi chỉ để làm giao diện trông "xanh".

## 12. Đo trải nghiệm nhà phát triển như đo một sản phẩm

Đếm số nút bấm trên portal hoặc số lần gọi CLI không đủ để biết IDP có giúp developer hay không. Nên đo theo **hành trình và kết quả**; phân đoạn theo team, template, môi trường và kênh để tìm ra điểm nghẽn.

| Chỉ số | Cách đo đề xuất | Câu hỏi có thể trả lời |
| --- | --- | --- |
| **Time to first successful deploy** | Thời gian từ lúc developer bắt đầu tạo service đến deploy đầu thành công | Golden path có giúp bắt đầu nhanh hơn? |
| **Self-service completion rate** | Tỷ lệ yêu cầu hoàn thành không cần đội platform thao tác thay | Nền tảng đã thực sự giảm ticket thủ công chưa? |
| **Request success / failure rate** | Theo loại thao tác, kênh và nguyên nhân lỗi | Tính tin cậy có đồng đều giữa các kênh? |
| **Time waiting for approval** | Thời gian ở trạng thái WAITING_APPROVAL | Chính sách nào gây tắc nghẽn? |
| **Retry and abandonment rate** | Số lần retry và yêu cầu bị bỏ giữa chừng | Form, CLI, API hay PR gây khó hiểu ở đâu? |
| **Adoption of golden paths** | Tỷ lệ service sử dụng template và luồng chuẩn | Các template có hữu ích và phù hợp nhu cầu không? |
| **Change lead time / rollback time** | Từ khi đề nghị thay đổi đến khi hệ thống sẵn sàng; thời gian phục hồi | Luồng Git và deployment có an toàn, nhanh? |
| **Developer satisfaction** | Phỏng vấn ngắn hoặc khảo sát theo tác vụ | Người dùng có tin tưởng và dễ tự tìm lời giải không? |

Cần thống nhất mốc đo: "yêu cầu đã gửi", "PR đã merge", "workflow xong" và "dịch vụ chạy khỏe" là các thời điểm khác nhau. Đừng tối ưu thời gian gửi form mà bỏ qua thời gian chờ approval, hoàn nguyên hay khắc phục lỗi.

Dữ liệu định lượng nên đi cùng phản hồi định tính. Một CLI có thời gian thực thi rất nhanh vẫn có thể gây khó dùng nếu lỗi không rõ; portal có nhiều lượt truy cập chưa chắc giúp người dùng hoàn thành công việc.

## 13. Thứ tự triển khai thực tế cho nhóm platform

Khi nguồn lực có hạn, có thể phát triển IDP theo từng lớp năng lực:

1. **Chọn một hành trình có nhu cầu cao:** chẳng hạn tạo service REST chuẩn hoặc cấp môi trường dev; phỏng vấn developer để xác nhận điểm đau, đầu ra và yêu cầu quyền.
2. **Chuẩn hóa catalog, template và service ownership:** mỗi service có ID, owner, môi trường, liên kết repository và tài liệu tối thiểu.
3. **Thiết kế request schema + operation model:** versioning, validation, trạng thái bất đồng bộ, idempotency, audit và các lỗi thường gặp.
4. **Xây backend và policy thống nhất:** xác thực, phân quyền, quota, approval và controller/workflow thực thi. Kiểm tra được bằng API.
5. **Chọn lối vào mặc định theo hành trình:** portal nếu cần khám phá và onboarding; CLI nếu tác vụ chủ yếu lặp lại; API nếu khách hàng đầu tiên là hệ thống tự động.
6. **Tích hợp Git cho những trạng thái cần review và khai báo:** định nghĩa rõ manifest ownership, kiểm tra PR, reconciliation và báo kết quả sau merge.
7. **Bổ sung quan sát và cải tiến:** đo thời gian hoàn thành, lỗi, chờ review, mức sử dụng golden path; sửa điểm nghẽn trước khi thêm nhiều tính năng.

Ưu tiên **một hành trình hoàn chỉnh từ yêu cầu tới kết quả** hơn là mở rộng bốn giao diện cùng lúc nhưng thiếu backend hoặc không có trạng thái sau khi gửi. Khi domain contract ổn định, thêm kênh mới sẽ dễ hơn nhiều.

### Checklist trước khi đưa một hành trình vào sử dụng

- [ ] Người dùng mục tiêu, ngữ cảnh và tiêu chí hoàn thành đã được xác định.
- [ ] Catalog, owner và golden path đủ rõ để người dùng tự quyết định.
- [ ] Mô hình yêu cầu và quyền truy cập đồng nhất trên portal, CLI, API và Git.
- [ ] Có validation, preview/diff và chính sách an toàn phù hợp mức rủi ro.
- [ ] Có operation ID, trạng thái bất đồng bộ và liên kết kết quả.
- [ ] Lỗi có hướng xử lý; retry, cleanup và rollback được thiết kế.
- [ ] Git-managed fields có nguồn sự thật và luồng thay đổi rõ ràng.
- [ ] Không đưa bí mật vào manifest, log, output CLI hoặc PR.
- [ ] Có tài liệu, ví dụ dùng được và đường hỗ trợ khi self-service thất bại.
- [ ] Có chỉ số đo thành công của hành trình và kênh truy cập.

## 14. Kết luận thiết kế

**Chọn giao diện từ hành trình:** portal để khám phá và hướng dẫn; CLI để thao tác nhanh, lặp lại; API để tích hợp tự động; Git + PR để kiểm soát thay đổi khai báo. Một IDP trưởng thành cho phép người dùng di chuyển giữa các kênh mà vẫn thấy cùng service, policy, lịch sử và trạng thái.

Đầu tư có tác động lớn nhất nằm ở **hợp đồng nền tảng thống nhất, golden path đáng tin cậy, guardrail tự động và phản hồi kết quả rõ ràng**. Khi những thành phần này vững, mỗi kênh chỉ còn là một cách sử dụng năng lực tự phục vụ phù hợp với người dùng và thời điểm của họ.
