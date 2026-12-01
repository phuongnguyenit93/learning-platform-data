# Đồng bộ dữ liệu từ Git, hệ thống danh tính và nền tảng triển khai

## 1. Vì sao service catalog cần nhiều nguồn dữ liệu?

Service catalog là danh mục có cấu trúc về các dịch vụ, nhóm sở hữu, repository, môi trường, dependency và thông tin vận hành. Trong một Internal Developer Platform (IDP), catalog giúp lập trình viên khám phá dịch vụ, tìm đúng owner, hiểu quan hệ phụ thuộc và truy cập các công cụ cần thiết để phát triển hoặc xử lý sự cố.

Thông tin về một dịch vụ thường nằm ở nhiều hệ thống. Git lưu mã nguồn và các tệp mô tả dự án; hệ thống danh tính quản lý người dùng, nhóm và thành viên; nền tảng triển khai biết workload nào đang chạy, ở môi trường nào và trạng thái ra sao. Nếu catalog chỉ dựa vào một nguồn, nó sẽ thiếu một phần bức tranh. Nếu sao chép dữ liệu từ mọi nơi mà không xác định nguồn có thẩm quyền, thông tin dễ mâu thuẫn và lỗi thời.

Vì vậy, đồng bộ catalog cần hai nguyên tắc: **mỗi loại dữ liệu có nguồn chịu trách nhiệm rõ ràng**, và **catalog kết hợp dữ liệu từ các nguồn thành một mô hình nhất quán có thể truy vết**. Catalog thường là lớp tổng hợp và khám phá; nó không nhất thiết thay thế hệ thống quản lý mã nguồn, directory hay control plane triển khai.

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, service catalog là một capability quan trọng giúp IDP trở thành sản phẩm nội bộ. Catalog cần cung cấp dữ liệu đủ tin cậy để các workflow tự phục vụ, policy và trải nghiệm vận hành có thể dựa vào.

## 2. Ba nguồn dữ liệu chính và trách nhiệm của chúng

### 2.1. Git: mô tả dịch vụ và thông tin phát triển

Git hosting là nguồn phù hợp cho những thông tin được quản lý cùng mã nguồn và quy trình review. Một repository có thể chứa tệp metadata như `catalog-info.yaml`, `service.yaml` hoặc tên quy ước của tổ chức.

Thông tin thường lấy từ Git gồm:

- Tên định danh và mô tả dịch vụ.
- Loại component, runtime hoặc ngôn ngữ chính.
- Repository URL và nhánh mặc định.
- Owner hoặc nhóm chịu trách nhiệm được khai báo.
- Liên kết tài liệu, runbook và API specification.
- Các dependency được khai báo ở mức ứng dụng.
- Metadata phục vụ build, template hoặc quy trình phát triển.

Git cung cấp lịch sử thay đổi, review và quyền kiểm soát phiên bản. Điều này giúp metadata thay đổi theo cùng quy trình quản lý mã nguồn. Tuy nhiên, một khai báo trong Git chỉ thể hiện thông tin mong muốn hoặc được nhóm công bố; nó không chứng minh rằng dịch vụ đang chạy thành công ở production.

### 2.2. Hệ thống danh tính: người dùng, nhóm và quyền sở hữu

Identity provider hoặc directory (ví dụ hệ thống quản lý danh tính doanh nghiệp) là nguồn có thẩm quyền cho danh tính người dùng, nhóm, trạng thái tài khoản và quan hệ thành viên.

Các trường thường đồng bộ gồm:

- Định danh ổn định của người dùng và nhóm.
- Tên hiển thị, email công việc hoặc thông tin liên hệ được phép công bố.
- Trạng thái hoạt động của tài khoản và nhóm.
- Quan hệ thành viên, nhóm cha/con hoặc nhóm chức năng.
- Thông tin cần thiết để xác định owner và quyền truy cập.

Catalog có thể hiển thị tên nhóm thân thiện, nhưng nên liên kết bằng ID ổn định thay vì chỉ dùng tên hiển thị. Tên nhóm có thể đổi, trùng hoặc khác cách viết giữa các hệ thống. Việc một người là thành viên nhóm cũng cần được cập nhật khi membership thay đổi.

Directory xác nhận nhóm và người dùng có tồn tại, nhưng không nhất thiết là nơi quyết định dịch vụ nào thuộc về nhóm nào. Quan hệ service-to-owner có thể được khai báo trong metadata của repository hoặc trong một hệ thống ownership chuyên dụng; catalog cần xác định nguồn nào có thẩm quyền cho quan hệ đó.

### 2.3. Nền tảng triển khai: trạng thái thực tế và vị trí chạy

Nền tảng triển khai hoặc runtime platform là nguồn tốt nhất cho thông tin quan sát được về workload. Ví dụ gồm Kubernetes, cloud deployment service, container platform hoặc hệ thống điều phối release.

Thông tin có thể lấy từ nguồn này gồm:

- Workload hoặc deployment đang tồn tại.
- Môi trường, cluster, namespace hoặc region.
- Artifact, image hoặc phiên bản đang chạy.
- Trạng thái rollout, health và số replica.
- Endpoint hoặc tham chiếu tới tài nguyên được phép hiển thị.
- Thời điểm triển khai và phiên bản cấu hình.
- Trạng thái tài nguyên phụ thuộc nếu nền tảng cung cấp.

Đây là dữ liệu về trạng thái thực tế. Nó có thể khác với mô tả trong Git do deployment chưa chạy, rollout thất bại, thay đổi thủ công hoặc drift. Catalog cần biểu diễn được sự khác biệt giữa thông tin khai báo và thông tin quan sát.

## 3. Xác định nguồn có thẩm quyền cho từng trường

Không nên chọn một hệ thống làm nguồn chân lý cho toàn bộ catalog. Hãy phân quyền dữ liệu theo trường hoặc nhóm trường.

| Dữ liệu | Nguồn có thẩm quyền thường gặp | Catalog sử dụng để |
|---|---|---|
| Mô tả và loại dịch vụ | Metadata được review trong Git hoặc registry dịch vụ được chỉ định | Khám phá và phân loại dịch vụ |
| Repository URL | Git hosting | Liên kết tới mã nguồn |
| Owner được khai báo | Metadata trong Git hoặc hệ thống ownership được tổ chức chỉ định | Hiển thị trách nhiệm dịch vụ |
| ID và trạng thái nhóm/người dùng | Identity provider hoặc directory | Xác minh owner và người dùng |
| Thành viên nhóm | Identity provider hoặc directory | Kiểm tra quan hệ thành viên và quyền |
| Môi trường và deployment thực tế | Nền tảng triển khai | Hiển thị nơi dịch vụ đang chạy |
| Image/version đang chạy | Deployment platform hoặc release system | So sánh trạng thái runtime với bản phát hành mong muốn |
| Health và rollout status | Runtime platform và hệ thống health check | Theo dõi vận hành |
| Dependency khai báo | Metadata trong Git hoặc registry có thẩm quyền | Hiểu quan hệ ở mức thiết kế |
| Dependency quan sát được | Telemetry hoặc runtime platform nếu có khả năng xác định | Hỗ trợ điều tra quan hệ thực tế |

Một trường có thể có nhiều bản biểu diễn nhưng cần một nguồn chính để giải quyết xung đột. Ví dụ, repository metadata khai báo owner là `team-commerce`; directory xác nhận nhóm đó tồn tại và đang hoạt động. Catalog có thể hiển thị tên nhóm từ directory nhưng vẫn lấy quan hệ ownership từ metadata đã review.

Nếu một tổ chức dùng hệ thống ownership riêng, cần ghi rõ hệ thống đó thay thế hay bổ sung vai trò của Git. Tránh để hai nguồn cùng có quyền sửa một trường mà không có quy tắc ưu tiên.

## 4. Mô hình dữ liệu hợp nhất trong catalog

Catalog cần một mô hình chung để chuẩn hóa dữ liệu đến từ các hệ thống khác nhau. Các thực thể phổ biến gồm:

- **Component/service:** đơn vị phần mềm có owner và vòng đời.
- **Group/team:** nhóm chịu trách nhiệm hoặc cung cấp năng lực.
- **User:** người dùng có định danh và quan hệ thành viên.
- **Repository:** nơi lưu mã nguồn và metadata.
- **Deployment:** một lần hoặc một bản triển khai của service vào môi trường.
- **Environment:** phạm vi như development, staging hoặc production.
- **Resource:** database, queue, bucket hoặc tài nguyên khác được liên kết với service.
- **Dependency/relationship:** quan hệ giữa component, group, repository, deployment và resource.

Ví dụ cấu trúc metadata khai báo trong Git:

```yaml
apiVersion: platform.example/v1
kind: Service
metadata:
  name: order-status-api
  description: API tra cứu trạng thái đơn hàng
  owner: team-commerce
spec:
  type: service
  lifecycle: production
  repository: https://git.example/commerce/order-status-api
  runtime: java
  dependsOn:
    - resource:database-orders
```

Catalog có thể chuẩn hóa bản ghi thành mô hình nội bộ như sau:

```yaml
service:
  id: service:order-status-api
  name: order-status-api
  ownerRef: group:team-commerce
  repositoryRef: repository:commerce/order-status-api
  runtime: java
  declaredLifecycle: production
  dependencies:
    - resource:database-orders
  deployments:
    - environmentRef: environment:development
      observedStatus: healthy
      runningVersion: 2.4.1
    - environmentRef: environment:production
      observedStatus: progressing
      runningVersion: 2.4.0
```

Đây là ví dụ minh họa, không phải schema bắt buộc. Cần phân biệt `declaredLifecycle` với trạng thái deployment thực tế. Một service có vòng đời sản phẩm là production nhưng có thể chưa có bản triển khai production, hoặc rollout production đang lỗi.

### 4.1. Định danh ổn định và liên kết thực thể

Không nên dùng tên hiển thị làm khóa duy nhất. Hãy dùng định danh ổn định cho service, group, user, repository và deployment. Nếu một nhóm đổi tên, catalog cập nhật tên hiển thị mà không làm mất liên kết từ service tới group.

Khi hai nguồn dùng ID khác nhau, cần bảng ánh xạ hoặc quy tắc resolve rõ ràng. Ví dụ, `team-commerce` trong metadata Git có thể được ánh xạ tới group UUID trong directory. Không nên suy ra danh tính chỉ bằng cách so sánh chuỗi tên không chuẩn hóa.

### 4.2. Nguồn gốc và thời điểm cập nhật

Với mỗi trường được đồng bộ, nên lưu thông tin provenance tối thiểu:

- Nguồn dữ liệu và định danh bản ghi nguồn.
- Thời điểm nguồn thay đổi hoặc thời điểm catalog lấy dữ liệu.
- Phiên bản, commit SHA, event ID hoặc resource version nếu có.
- Trạng thái đồng bộ và lỗi gần nhất.

Provenance giúp trả lời vì sao catalog hiển thị một giá trị, dữ liệu có mới không và cần kiểm tra hệ thống nào khi xảy ra sai lệch.

## 5. Các cách đồng bộ dữ liệu

Không có một cơ chế đồng bộ phù hợp cho mọi nguồn. IDP thường kết hợp polling, webhook/event và truy vấn theo yêu cầu.

### 5.1. Pull hoặc polling

Catalog chủ động gọi API của nguồn theo chu kỳ để lấy thay đổi. Cách này dễ triển khai khi hệ thống nguồn không hỗ trợ event hoặc khi cần một lượt đồng bộ đầy đủ định kỳ.

Ưu điểm:

- Không phụ thuộc vào khả năng gửi webhook từ hệ thống nguồn.
- Có thể chạy đồng bộ đầy đủ để sửa sai lệch đã bỏ lỡ.
- Dễ kiểm soát tốc độ và thời điểm lấy dữ liệu.

Hạn chế:

- Dữ liệu có độ trễ giữa hai lần polling.
- Poll quá thường xuyên làm tăng tải và có thể gặp rate limit.
- Phải xử lý phân trang, checkpoint và dữ liệu thay đổi trong lúc quét.

Nên dùng cursor, timestamp hoặc resource version để lấy phần thay đổi kể từ lần đồng bộ trước nếu API hỗ trợ. Định kỳ vẫn cần full sync để phát hiện bản ghi bị bỏ sót hoặc trạng thái không còn khớp.

### 5.2. Push qua webhook hoặc event

Hệ thống nguồn gửi thông báo khi repository, membership hoặc deployment thay đổi. Catalog nhận event, xác thực nguồn gửi rồi cập nhật hoặc đánh dấu thực thể cần làm mới.

Ưu điểm:

- Độ trễ thấp hơn polling chu kỳ dài.
- Chỉ xử lý những thực thể có thay đổi.
- Có thể phản ánh nhanh sự kiện quan trọng như owner bị vô hiệu hóa hoặc rollout thất bại.

Hạn chế:

- Event có thể bị gửi trùng, đến sai thứ tự hoặc bị mất.
- Endpoint nhận event cần bảo vệ và chịu được tải đột biến.
- Payload event có thể chỉ chứa thông tin thay đổi, không đủ để cập nhật toàn bộ thực thể.

Một cách an toàn là dùng event như tín hiệu để đọc lại bản ghi mới nhất từ nguồn có thẩm quyền. Nếu event cũ đến muộn, catalog không nên ghi đè dữ liệu mới bằng payload cũ.

### 5.3. Truy vấn theo yêu cầu

Một số thông tin cần mới tại thời điểm người dùng xem hoặc thực hiện hành động, chẳng hạn quyền hiện tại hoặc trạng thái rollout. Catalog có thể truy vấn nguồn trực tiếp hoặc dùng cache ngắn hạn với thời điểm cập nhật hiển thị rõ.

Không nên biến mọi trang catalog thành một chuỗi request đồng bộ tới nhiều hệ thống. Cần giới hạn timeout, cache, fallback và xử lý lỗi để một hệ thống nguồn chậm không làm trang dịch vụ không thể sử dụng.

### 5.4. Kết hợp các phương thức

Một thiết kế phổ biến:

- Webhook từ Git khi repository metadata thay đổi.
- Event từ identity provider khi group hoặc membership thay đổi.
- Event hoặc API watch từ nền tảng triển khai khi rollout thay đổi.
- Polling định kỳ để kiểm tra đầy đủ và sửa những event bị bỏ lỡ.
- Truy vấn trực tiếp hoặc cache ngắn hạn cho thông tin cần độ mới cao tại thời điểm thao tác.

```mermaid
flowchart LR
    G[Git hosting] -->|Webhook / API| I[Ingestion và xác thực]
    D[Identity provider] -->|Event / API| I
    P[Deployment platform] -->|Event / Watch / API| I
    I --> N[Chuẩn hóa và resolve ID]
    N --> V[Validate và kiểm tra nguồn có thẩm quyền]
    V --> C[Catalog store và relationship graph]
    S[Scheduled full sync] --> I
    C --> U[Portal / Search / Service detail]
    C --> W[Workflow và policy]
```

## 6. Quy trình đồng bộ từ đầu đến cuối

Một pipeline ingestion có thể chia thành các bước sau:

1. **Nhận thay đổi:** lấy webhook, event, API response hoặc bản ghi từ lượt polling.
2. **Xác thực nguồn:** kiểm tra chữ ký webhook, token, quyền API và định danh tenant hoặc project.
3. **Chuẩn hóa payload:** chuyển cấu trúc riêng của từng nguồn thành định dạng nội bộ.
4. **Resolve định danh:** ánh xạ repository, group, user, service và deployment tới thực thể catalog.
5. **Validate:** kiểm tra schema, trường bắt buộc, quan hệ và quy tắc dữ liệu.
6. **Áp dụng quy tắc nguồn có thẩm quyền:** chỉ cập nhật những trường mà nguồn gửi có quyền quyết định.
7. **Upsert có tính lặp an toàn:** tạo hoặc cập nhật thực thể mà không sinh bản ghi trùng.
8. **Cập nhật quan hệ và chỉ mục:** làm mới dependency, owner, tìm kiếm và liên kết.
9. **Ghi provenance và trạng thái đồng bộ:** lưu thời điểm, phiên bản nguồn, kết quả và lỗi.
10. **Phát tín hiệu cho consumer:** thông báo cho portal, workflow hoặc policy khi dữ liệu liên quan thay đổi.

Các bước nên có metric và log riêng để đội nền tảng xác định lỗi do nguồn, xác thực, mapping, validation hay lưu trữ.

## 7. Xử lý xung đột và dữ liệu không nhất quán

Xung đột xảy ra khi hai nguồn cung cấp giá trị khác nhau cho cùng một thông tin, hoặc khi một nguồn thay đổi trong lúc catalog đang đồng bộ.

Ví dụ, metadata Git khai báo owner là `team-commerce`, nhưng catalog hiện lưu `team-platform`. Trước khi ghi đè, hệ thống cần biết nguồn nào có thẩm quyền cho ownership. Nếu Git được chỉ định là nguồn chính, catalog cập nhật owner theo Git sau khi xác minh `team-commerce` tồn tại trong directory. Nếu nhóm không tồn tại, bản ghi có thể chuyển sang trạng thái `ownership_unresolved` và yêu cầu xử lý; không nên âm thầm thay bằng một nhóm khác.

Một số quy tắc cần áp dụng:

- **Một nguồn chính cho mỗi trường:** tránh last-write-wins giữa các nguồn không tương đương.
- **Event version hoặc timestamp:** bỏ qua event cũ nếu đã có phiên bản mới hơn, nhưng không dựa vào đồng hồ không đồng bộ nếu nguồn cung cấp sequence hoặc resource version đáng tin cậy.
- **Giữ trạng thái chưa xác định:** khi không resolve được owner hoặc dependency, đánh dấu rõ thay vì tạo liên kết giả.
- **Không xóa ngay khi mất dữ liệu tạm thời:** một API timeout không có nghĩa repository hoặc user đã bị xóa.
- **Xử lý xóa có chủ đích:** dùng tombstone hoặc trạng thái retired/deleted để phân biệt xóa thật với bản ghi tạm thời không xuất hiện trong lần quét lỗi.
- **Audit thay đổi:** ghi lại giá trị trước/sau, nguồn, phiên bản và thời điểm cập nhật theo chính sách lưu trữ.

### 7.1. Xử lý đổi tên và chuyển owner

Đổi tên repository hoặc nhóm không nên tạo thực thể mới nếu định danh ổn định vẫn giữ nguyên. Catalog cần cập nhật tên và các liên kết hiển thị. Nếu service chuyển owner, cần kiểm tra nhóm mới tồn tại, có trạng thái hoạt động và được phép sở hữu loại dịch vụ đó.

### 7.2. Xử lý bản ghi bị xóa

Khi repository bị archive hoặc xóa, catalog cần phân biệt trạng thái đó với lỗi đồng bộ. Một quy trình có thể đánh dấu service là `retired` hoặc `orphaned`, giữ lịch sử và yêu cầu xác nhận trước khi xóa hoàn toàn metadata. Với nhóm bị vô hiệu hóa, các service đang tham chiếu cần được đánh dấu cần chuyển owner.

## 8. Độ mới dữ liệu và chiến lược reconciliation

Không phải mọi trường cần cập nhật với cùng tốc độ. Thông tin mô tả hoặc tài liệu có thể chấp nhận độ trễ vài phút; membership và quyền có thể cần cập nhật nhanh hơn; trạng thái deployment có thể cần gần thời gian thực khi người dùng đang theo dõi rollout.

Hãy đặt mục tiêu freshness theo loại dữ liệu:

| Loại dữ liệu | Độ mới mong muốn | Cách đồng bộ gợi ý |
|---|---|---|
| Mô tả và metadata repository | Vài phút thường có thể chấp nhận | Webhook cộng full sync định kỳ |
| Group và membership | Theo thay đổi danh tính, cần cập nhật kịp thời | Event cộng kiểm tra định kỳ |
| Deployment status | Nhanh khi có rollout, nhưng có thể dùng cache ngắn hạn | Watch/event cộng truy vấn trạng thái |
| Health và replica count | Phụ thuộc nhu cầu vận hành | Telemetry hoặc runtime API với cache phù hợp |
| Dependency khai báo | Theo commit hoặc thay đổi metadata | Git webhook và xử lý commit mới nhất |

**Reconciliation** là lượt so sánh dữ liệu catalog với nguồn có thẩm quyền để phát hiện và sửa sai lệch. Nó có thể chạy định kỳ hoặc theo yêu cầu sau khi nhận event. Reconciliation cần:

- So sánh theo định danh ổn định và nguồn dữ liệu.
- Phát hiện bản ghi mới, thay đổi, bị xóa hoặc không còn resolve được.
- Chỉ cập nhật trường thuộc quyền của nguồn tương ứng.
- Có checkpoint để tiếp tục sau lỗi và tránh quét lại không cần thiết.
- Có full sync định kỳ để phục hồi event bị bỏ lỡ.
- Đưa lỗi lặp lại vào hàng chờ xử lý hoặc cảnh báo owner thay vì retry vô hạn.

Không nên coi một lượt đồng bộ thành công là bằng chứng catalog luôn mới. Cần theo dõi tuổi của dữ liệu và thời điểm đồng bộ gần nhất cho từng nguồn.

## 9. Bảo mật khi tích hợp nguồn dữ liệu

Catalog tập hợp thông tin về cấu trúc tổ chức và hệ thống, nên việc đồng bộ phải bảo vệ cả nguồn lẫn dữ liệu hợp nhất.

- Dùng credential riêng cho từng nguồn và cấp quyền đọc tối thiểu cần thiết.
- Xác thực webhook bằng chữ ký hoặc cơ chế tương đương; kiểm tra timestamp và chống replay khi hệ thống hỗ trợ.
- Bảo vệ token trong secret manager, xoay vòng và không ghi token vào log.
- Kiểm tra quyền người dùng khi hiển thị dữ liệu nhạy cảm hoặc liên kết tới hệ thống nguồn.
- Không công khai email, membership hoặc endpoint nội bộ nếu người xem không có quyền.
- Giới hạn payload, kích thước batch và tốc độ xử lý để chống lạm dụng.
- Làm sạch dữ liệu nguồn trước khi hiển thị; metadata từ repository không được xem là chỉ thị cho hệ thống thực thi.
- Ghi audit cho thay đổi owner, quyền, trạng thái retired và các hành động đồng bộ nhạy cảm.

Đặc biệt, metadata trong Git là dữ liệu đầu vào. Pipeline ingestion cần kiểm tra schema và policy; không thực thi nội dung tùy ý từ metadata như shell command hoặc script chỉ vì tệp nằm trong repository.

## 10. Quan sát và vận hành pipeline đồng bộ

Đội nền tảng cần theo dõi chất lượng đồng bộ ở cấp nguồn, pipeline và thực thể.

| Nhóm | Chỉ số gợi ý | Ý nghĩa |
|---|---|---|
| Độ mới | Tuổi dữ liệu lớn nhất, thời gian từ source change đến catalog update | Catalog có phản ánh thay đổi đủ nhanh không? |
| Độ đầy đủ | Số service thiếu owner, repository hoặc environment; tỷ lệ record được resolve | Dữ liệu có đủ để hỗ trợ workflow không? |
| Độ chính xác | Số xung đột, mapping lỗi, quan hệ mồ côi và bản ghi trùng | Mô hình hợp nhất có đáng tin cậy không? |
| Độ tin cậy | Tỷ lệ webhook/API thành công, số lần retry, queue lag | Pipeline có xử lý ổn định không? |
| Hiệu năng | Thời gian ingest, kích thước batch, API rate limit | Đồng bộ có gây tải quá mức cho nguồn không? |
| Khả năng xử lý | Số lỗi chưa giải quyết, thời gian khắc phục, số tombstone chờ xử lý | Có dữ liệu lỗi tồn đọng không? |

Mỗi record hoặc event nên có correlation ID, source identifier và phiên bản nguồn để điều tra. Dashboard cần phân biệt lỗi xác thực, lỗi schema, lỗi resolve, lỗi lưu trữ và nguồn không sẵn sàng. Cảnh báo nên tập trung vào tác động, ví dụ tỷ lệ service không có owner tăng hoặc deployment status đã quá cũ.

## 11. Ví dụ xuyên suốt: đồng bộ một service từ ba nguồn

Nhóm Commerce duy trì repository `order-status-api` trên Git. Tệp metadata khai báo owner `team-commerce`, runtime Java và dependency tới `database-orders`. Directory chứa nhóm `team-commerce` cùng các thành viên. Nền tảng triển khai có workload `order-status-api` ở development và production.

**Từ Git:** catalog nhận webhook sau commit thay đổi metadata, tải tệp mới, kiểm tra schema và đọc khai báo service. Nó lấy repository URL, tên, runtime, owner và dependency.

**Từ directory:** catalog resolve `team-commerce` thành group ID ổn định, lấy tên hiển thị và trạng thái nhóm. Nếu nhóm không tồn tại hoặc bị vô hiệu hóa, catalog đánh dấu ownership chưa được xác minh và phát cảnh báo cho quy trình quản trị phù hợp.

**Từ deployment platform:** catalog nhận event rollout hoặc truy vấn API để xác định môi trường, image version, trạng thái và thời điểm triển khai. Production có thể đang chạy phiên bản `2.4.0`, trong khi development đã chạy `2.4.1`.

**Hợp nhất:** trang service hiển thị một thực thể `order-status-api` với liên kết repository, owner đã resolve, dependency khai báo và các deployment quan sát được. Khi Git đổi owner, directory đổi tên nhóm hoặc production rollout thất bại, pipeline cập nhật phần dữ liệu tương ứng và giữ lại nguồn gốc của thay đổi.

```mermaid
sequenceDiagram
    participant Git as Git hosting
    participant IdP as Identity directory
    participant Run as Deployment platform
    participant Cat as Catalog ingestion
    participant DB as Catalog store
    Git->>Cat: Webhook commit metadata
    Cat->>Git: Đọc metadata mới nhất
    Cat->>IdP: Resolve group owner
    IdP-->>Cat: Group ID, display name, status
    Cat->>Run: Lấy deployment status
    Run-->>Cat: Environment, version, health
    Cat->>Cat: Normalize, validate, resolve relationships
    Cat->>DB: Upsert service và deployments
    DB-->>Cat: Ghi nhận phiên bản catalog
```

Khi người dùng mở catalog, họ có thể xem ai sở hữu dịch vụ, mã nguồn ở đâu, dependency nào được khai báo và phiên bản nào đang chạy ở từng môi trường. Các thông tin này được tổng hợp từ nguồn phù hợp thay vì yêu cầu nhóm phát triển nhập lại cùng một dữ liệu ở nhiều nơi.

## 12. Những sai lầm thường gặp

- **Coi một nguồn là chân lý cho mọi trường:** Git không biết chắc trạng thái runtime, còn deployment platform không nhất thiết biết owner chính thức. Hãy xác định nguồn theo từng trường.
- **Dùng tên hiển thị làm khóa:** đổi tên nhóm có thể làm đứt quan hệ. Hãy dùng ID ổn định và ánh xạ rõ ràng.
- **Tin event luôn đến đúng một lần và đúng thứ tự:** event trùng hoặc đến muộn có thể ghi đè dữ liệu mới. Hãy kiểm tra version và đọc lại nguồn khi cần.
- **Xóa bản ghi khi một lượt sync thất bại:** lỗi API tạm thời có thể làm catalog mất hàng loạt service. Chỉ đánh dấu xóa khi có bằng chứng từ nguồn có thẩm quyền.
- **Không có full sync:** event bị bỏ lỡ khiến dữ liệu sai lệch kéo dài. Hãy chạy reconciliation định kỳ.
- **Không phân biệt khai báo với trạng thái thực tế:** service được mô tả là production không có nghĩa deployment đang khỏe. Hãy lưu hai góc nhìn riêng.
- **Đồng bộ mọi dữ liệu mà không xét quyền:** catalog có thể làm lộ membership hoặc endpoint nội bộ. Hãy áp dụng quyền ở lớp hiển thị và API.
- **Không lưu provenance:** khó biết giá trị đến từ đâu và đã cũ bao lâu. Hãy ghi nguồn, phiên bản và thời điểm đồng bộ.
- **Retry vô hạn:** một bản ghi lỗi có thể làm nghẽn pipeline. Hãy giới hạn retry và đưa lỗi kéo dài vào hàng chờ xử lý.

## 13. Kết luận

Service catalog cần hợp nhất dữ liệu từ Git, hệ thống danh tính và nền tảng triển khai để mô tả dịch vụ từ mã nguồn, ownership đến trạng thái runtime. Git thường cung cấp metadata được review cùng mã nguồn; directory cung cấp danh tính và quan hệ nhóm; deployment platform cung cấp trạng thái triển khai quan sát được.

Để đồng bộ tin cậy, IDP cần xác định nguồn có thẩm quyền theo từng trường, dùng định danh ổn định, chuẩn hóa dữ liệu, bảo vệ webhook/API, xử lý event trùng hoặc đến muộn, chạy reconciliation định kỳ và lưu provenance. Khi catalog thể hiện rõ dữ liệu khai báo, dữ liệu đã resolve và trạng thái quan sát, nó trở thành nền tảng đáng tin cậy cho khám phá dịch vụ, workflow tự phục vụ và vận hành nội bộ.
