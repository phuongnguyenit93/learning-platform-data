# Cập nhật descriptor và xác minh thời điểm dữ liệu có hiệu lực

## Mục tiêu học tập

Sau bài học thuộc chương **Vòng đời entity**, bạn có thể:

1. Cập nhật `catalog-info.yaml` qua đúng nguồn có thẩm quyền và quy trình review.
2. Mô tả các mốc từ lúc thay đổi được merge đến khi final entity xuất hiện trong Catalog API.
3. Phân biệt lịch đồng bộ của entity provider với chu kỳ processing và stitching của Catalog.
4. Dùng Catalog API để yêu cầu refresh và đọc lại entity nhằm xác nhận dữ liệu đã có hiệu lực.
5. Điều tra dữ liệu cũ, relation chưa cập nhật, processing error và thay đổi định danh entity.

Trong mô-đun **DEVOPS_BACKSTAGE**, Software Catalog là lớp tổng hợp metadata để lập trình viên tìm service, API, owner, System, tài liệu và quan hệ phụ thuộc. Nguồn metadata thường nằm cạnh mã nguồn trong Git, chẳng hạn file `catalog-info.yaml`. Khi file thay đổi, thông tin không nhất thiết xuất hiện ngay lập tức trên portal: Backstage phải phát hiện thay đổi, ingest entity, chạy processing và stitching trước khi final entity được phục vụ. Bài học này hướng dẫn cách cập nhật đúng nguồn và xác minh chính xác thời điểm dữ liệu có hiệu lực.

## 1. Descriptor là nguồn khai báo, Catalog là nơi đọc dữ liệu đã xử lý

Một Component có thể được khai báo bằng descriptor như sau:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: invoice-api
  title: Invoice API
  description: API phát hành và tra cứu hóa đơn
  annotations:
    backstage.io/techdocs-ref: dir:.
    github.com/project-slug: example-org/invoice-api
spec:
  type: service
  lifecycle: production
  owner: group:default/team-billing
  system: billing-platform
  dependsOn:
    - resource:default/invoice-db
```

File này là hợp đồng khai báo được nhóm sở hữu duy trì. Catalog đọc file từ location hoặc provider đã cấu hình, sau đó xử lý và tạo final entity. Final entity có thể chứa các trường không được viết trực tiếp trong descriptor, chẳng hạn `relations`, UID, ETag, annotation quản lý location và trạng thái xử lý.

Vì vậy, khi cần đổi owner, mô tả, lifecycle hoặc dependency, hãy cập nhật descriptor tại nguồn có thẩm quyền. Không chỉnh trực tiếp final entity trong cơ sở dữ liệu Catalog để thay đổi một giá trị do Git quản lý: lần ingest tiếp theo có thể ghi lại kết quả từ nguồn, đồng thời bỏ qua quy trình review và audit.

## 2. Quy trình cập nhật descriptor

Với descriptor được quản lý trong Git, một quy trình phổ biến là:

1. Mở đúng repository, branch và đường dẫn `catalog-info.yaml` đang được Catalog sử dụng.
2. Xác nhận entity ref hiện tại (`kind:namespace/name`) và các entity được tham chiếu.
3. Sửa các trường cần thay đổi, giữ nguyên những metadata không thuộc phạm vi công việc.
4. Kiểm tra cú pháp YAML, schema descriptor và các giá trị tham chiếu.
5. Tạo pull request, review thay đổi theo quy trình của nhóm và merge vào branch mà location/provider theo dõi.
6. Chờ nguồn Catalog phát hiện thay đổi, sau đó kiểm tra processing và final entity.

Một số ứng dụng Backstage có thể hiển thị nút **Edit** trên trang entity. Khi tích hợp Git và quyền chỉnh sửa được cấu hình, nút này có thể đưa người dùng tới luồng sửa file nguồn hoặc tạo thay đổi trên Git. Dù thao tác bắt đầu từ portal, thay đổi vẫn cần được lưu vào nguồn có thẩm quyền và tuân theo quy trình review của tổ chức.

### Xác nhận đúng file và đúng branch

Một repository có thể có nhiều descriptor hoặc nhiều branch. Trước khi sửa, hãy kiểm tra:

- Entity đang mở có `metadata.name`, `metadata.namespace` và `kind` nào?
- Annotation hoặc location metadata cho biết descriptor đến từ URL/path nào?
- Catalog location trỏ đến branch, thư mục hoặc file nào?
- Provider có theo dõi đúng repository và branch vừa cập nhật không?
- Có descriptor trùng `kind`, namespace và name từ nguồn khác không?

Nếu sửa file không được Catalog ingest, portal sẽ không thay đổi. Nếu có nhiều descriptor cùng định danh, Catalog có thể chỉ xử lý một nguồn và ghi nhận các nguồn còn lại là trùng lặp; cần loại bỏ sự nhập nhằng ở nguồn thay vì liên tục sửa các bản sao.

## 3. Các mốc từ commit đến dữ liệu có hiệu lực

Backstage xử lý entity qua ba giai đoạn chính: **ingestion → processing → stitching**. Đây là lý do thời điểm merge thay đổi và thời điểm final entity được cập nhật có thể khác nhau.

```mermaid
sequenceDiagram
  actor Dev as Developer
  participant Git as Git repository
  participant Provider as Location / Entity Provider
  participant Catalog as Catalog Processing
  participant Stitch as Stitching
  participant API as Catalog API
  participant UI as Portal UI

  Dev->>Git: Commit và merge catalog-info.yaml
  Git-->>Provider: Thay đổi được phát hiện theo cơ chế provider
  Provider->>Catalog: Cập nhật raw entity
  Catalog->>Catalog: Validate và chạy processors
  Catalog->>Stitch: Gửi entity, relations và errors
  Stitch->>API: Lưu final entity
  API-->>UI: Trả entity đã xử lý
  UI-->>Dev: Hiển thị dữ liệu mới
```

### T0 – Thay đổi đã được lưu ở nguồn

T0 là lúc commit hoặc thay đổi được merge vào branch mà Catalog dự kiến theo dõi. Ở mốc này, Git đã có dữ liệu mới, nhưng chưa thể kết luận Catalog đã đọc được nó.

Nếu thay đổi còn nằm trong branch cá nhân hoặc pull request chưa merge, nguồn mà provider đang theo dõi có thể vẫn trả về descriptor cũ. Hãy ghi lại commit SHA, branch và thời điểm merge để có mốc đối chiếu.

### T1 – Provider hoặc location phát hiện thay đổi

Entity provider là thành phần quyết định lấy dữ liệu từ nguồn bên ngoài bằng cách nào và khi nào. Provider có thể chạy theo lịch, phản ứng với sự kiện, webhook hoặc cơ chế đồng bộ của hệ thống tích hợp. Một số location provider theo dõi thay đổi của location database; các provider khác chủ động quét nguồn theo lịch riêng.

Không có một lịch quét chung áp dụng cho tất cả provider. Cần xem cấu hình và cách triển khai của provider đang dùng. Một lần Git merge thành công không đồng nghĩa provider đã phát sự kiện cập nhật.

### T2 – Processing hoàn tất

Raw entity được đưa qua các policy và processor. Các bước này có thể kiểm tra schema, chuẩn hóa dữ liệu, làm giàu annotation, phát sinh entity con, tạo relation hoặc ghi processing error.

Một descriptor có cú pháp YAML hợp lệ vẫn có thể không tạo ra kết quả mong đợi nếu entity ref sai, kind không được phép, trường `spec` không hợp lệ hoặc processor gặp lỗi.

### T3 – Stitching tạo final entity

Stitching kết hợp entity đã xử lý, relation, metadata quản lý và thông tin lỗi thành final entity. Catalog API phục vụ final entity sau khi quá trình này hoàn tất. Đây là mốc phù hợp để xác nhận một thay đổi đã có hiệu lực trong Catalog.

### T4 – Giao diện hiển thị

Sau khi Catalog API trả dữ liệu mới, giao diện có thể cần tải lại trang hoặc làm mới truy vấn. Cache ở frontend, plugin hoặc proxy cũng có thể khiến người dùng thấy dữ liệu cũ trong thời gian ngắn. Vì vậy khi cần xác minh chính xác, hãy đọc Catalog API trước, rồi mới kiểm tra cách UI trình bày.

## 4. Không nhầm lịch provider, processing và stitching

Các cơ chế này có trách nhiệm khác nhau:

| Cơ chế | Nhiệm vụ | Điều nó không đảm bảo |
| --- | --- | --- |
| **Entity provider / location** | Đưa entity mới, cập nhật hoặc xóa từ nguồn có thẩm quyền vào Catalog | Không đảm bảo entity đã processing và stitching xong |
| **Processing loop** | Chạy policy và processor trên raw entity đã ingest | Không tự quyết định thời điểm mọi nguồn ngoài được quét |
| **Stitching worker** | Tổng hợp processed entity, relation và errors thành final entity | Không thay thế việc lấy dữ liệu mới từ nguồn |
| **Frontend/plugin refresh** | Đọc lại dữ liệu để cập nhật giao diện | Không làm cho nguồn Git thay đổi hoặc sửa lỗi processing |

Ví dụ, `catalog.processingInterval` điều khiển chu kỳ processing của Catalog. Nó không phải lịch đồng bộ chung cho tất cả Git, LDAP, CMDB hoặc provider tùy chỉnh. Provider tự quyết định cách và thời điểm phát thay đổi. Giảm processing interval không nhất thiết làm Git được quét nhanh hơn, nhưng có thể tăng tải xử lý và số lần gọi hệ thống ngoài của processor.

Khi đặt kỳ vọng thời gian cập nhật, hãy xem cả lịch provider, tải processing, thời gian stitching và cache phía giao diện. Không cam kết một con số cố định nếu chưa đo trên môi trường thật.

## 5. Yêu cầu refresh một entity

Catalog API cung cấp endpoint `POST /refresh` để yêu cầu refresh entity theo `entityRef`. Endpoint nằm dưới base path của Catalog API, thường là `/api/catalog`.

Ví dụ body:

```json
{
  "entityRef": "component:default/invoice-api"
}
```

Ví dụ gọi API:

```bash
curl -X POST "https://portal.example.com/api/catalog/refresh" \
  -H "Authorization: Bearer $BACKSTAGE_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"entityRef":"component:default/invoice-api"}'
```

Token phải được cấp theo cơ chế identity và permission của Backstage; ví dụ trên dùng biến môi trường để tránh ghi token thật vào lệnh. Base URL và yêu cầu xác thực tùy môi trường.

**Refresh chỉ là yêu cầu Catalog làm mới entity liên quan.** Response thành công không chứng minh final entity đã cập nhật xong tại thời điểm response được trả về. Vẫn cần đọc lại entity qua Catalog API và kiểm tra trường mong đợi.

Refresh cũng không sửa descriptor, không merge pull request và không buộc một provider tùy chỉnh phải lấy dữ liệu từ hệ thống ngoài nếu provider đó không hỗ trợ cơ chế tương ứng. Nếu nguồn chưa có thay đổi hoặc provider chưa phát raw entity mới, final entity có thể vẫn giữ dữ liệu trước đó.

## 6. Xác minh final entity qua Catalog API

Catalog API trả về **final entities**, tức kết quả sau processing và stitching chứ không phải raw entity ban đầu. Endpoint đọc entity theo định danh có dạng:

```text
GET /api/catalog/entities/by-name/{kind}/{namespace}/{name}
```

Ví dụ:

```bash
curl "https://portal.example.com/api/catalog/entities/by-name/component/default/invoice-api" \
  -H "Authorization: Bearer $BACKSTAGE_TOKEN"
```

Khi kiểm tra, đối chiếu các phần sau:

| Trường | Cần xác minh |
| --- | --- |
| `kind`, `metadata.namespace`, `metadata.name` | Đúng entity và đúng định danh mong đợi |
| `metadata.title`, `metadata.description`, `metadata.tags` | Các metadata vừa sửa đã xuất hiện |
| `metadata.annotations` | Annotation nguồn có giá trị mới; annotation quản lý location phản ánh nguồn thực tế |
| `spec.owner`, `spec.lifecycle`, `spec.system` | Các trường khai báo đã được cập nhật |
| `relations` | Quan hệ `ownedBy`, `partOf`, `dependsOn`, `providesApi` hoặc `consumesApi` phản ánh descriptor mới |
| `status` | Có processing error hoặc thông tin cảnh báo cần xử lý không |

Nếu chỉ cần xác minh một số trường, Catalog API có hỗ trợ truy vấn và chọn field trong các endpoint phù hợp. Khi kiểm tra toàn diện, lấy entity đầy đủ để không bỏ sót quan hệ hoặc thông tin lỗi.

### Ví dụ thay đổi owner

Trước khi cập nhật:

```yaml
spec:
  owner: group:default/team-billing
```

Sau khi merge thay đổi:

```yaml
spec:
  owner: group:default/team-finance
```

Khi thay đổi đã có hiệu lực, final entity cần có `spec.owner` trỏ tới `group:default/team-finance` và relation `ownedBy` có `targetRef` tương ứng. Entity Group `team-finance` cũng cần tồn tại để trang owner có thể điều hướng đúng.

Nếu `spec.owner` đã mới nhưng relation chưa như mong đợi, hãy xem processing error, entity đích và custom processor. Không sửa tay `relations` trong response hay cơ sở dữ liệu.

## 7. Kiểm tra tính hợp lệ trước khi chờ Catalog

Trước khi merge, nên kiểm tra:

1. YAML parse được và không có lỗi thụt lề hoặc kiểu dữ liệu.
2. `apiVersion` và `kind` đúng với entity.
3. `metadata.name` và `metadata.namespace` tuân theo quy ước định danh.
4. Các trường `spec` đúng descriptor format của kind.
5. Các entity ref như owner, System, API và Resource đúng `kind:namespace/name`.
6. Entity đích tồn tại hoặc được đăng ký trong cùng luồng đồng bộ.
7. Annotation trỏ tới repository, tài liệu hoặc tài nguyên đúng.
8. Thay đổi không đưa secret vào descriptor hoặc metadata công khai.

Catalog API có endpoint `POST /validate-entity` để kiểm tra một entity đầu vào theo schema. Đây là một lớp kiểm tra hữu ích trong công cụ phát triển hoặc CI, nhưng không thay thế việc kiểm tra provider có nạp đúng nguồn hay relation đích có thực sự tồn tại sau processing.

## 8. Thay đổi định danh entity cần được xử lý riêng

Entity ref được tạo từ `kind`, `metadata.namespace` và `metadata.name`. Ví dụ:

```text
component:default/invoice-api
```

Nếu đổi `metadata.title` hoặc `description`, entity ref vẫn giữ nguyên. Nếu đổi `metadata.name`, `metadata.namespace` hoặc `kind`, entity ref thay đổi. Đây là thay đổi danh tính của entity trong Catalog, không đơn thuần là sửa nhãn hiển thị.

Khi đổi định danh, cần:

- Xác định entity ref mới và cập nhật mọi descriptor đang tham chiếu tới ref cũ.
- Cập nhật liên kết trong tài liệu, plugin mapping, template output và hệ thống ngoài nếu có.
- Kiểm tra các nguồn khác có còn phát entity ref cũ không.
- Theo dõi entity cũ và entity mới trong Catalog, xử lý việc loại bỏ nguồn cũ theo quy trình location/provider.
- Thông báo cho consumer sử dụng API hoặc liên kết Catalog nếu ref cũ đã được chia sẻ.

Không dùng API xóa entity trực tiếp để thay thế việc sửa nguồn đang quản lý entity. Entity vẫn được một location/provider phát ra có thể xuất hiện trở lại ở lần đồng bộ tiếp theo. Chỉ xóa entity orphan hoặc tháo nguồn theo quy trình phù hợp.

## 9. Điều tra khi dữ liệu chưa có hiệu lực

| Triệu chứng | Kiểm tra ở đâu | Hướng xử lý |
| --- | --- | --- |
| Git đã merge nhưng Catalog vẫn cũ | Branch, URL location, provider schedule/event | Xác nhận đúng branch/file và provider đã phát hiện thay đổi |
| Refresh trả thành công nhưng API vẫn cũ | Processing và stitching | Đọc lại sau đó, xem processing error và trạng thái công việc |
| Entity mới không xuất hiện | Location/provider, validation, allowed kinds | Xác nhận nguồn đã đăng ký, kind được phép và ref hợp lệ |
| `spec.owner` mới nhưng relation cũ | Processing, entity Group đích, custom processor | Kiểm tra target ref, processing error và final entity |
| Entity hiển thị nhưng có processing error | Backend processing status/log | Sửa lỗi YAML, policy, processor hoặc nguồn ngoài |
| UI cũ nhưng Catalog API đã mới | Browser cache, frontend query, plugin cache | Tải lại giao diện hoặc làm mới cache theo cấu hình |
| Entity cũ vẫn tồn tại sau khi đổi name | Nguồn location/provider cũ và entity ref cũ | Cập nhật mọi reference và loại bỏ nguồn cũ đúng quy trình |
| Thay đổi chỉ có ở pull request | Branch mà Catalog theo dõi | Merge vào branch được cấu hình hoặc điều chỉnh đúng location |

### Trình tự điều tra khuyến nghị

```mermaid
flowchart TD
  A["Descriptor đã thay đổi"] --> B{"Đã merge vào đúng branch?"}
  B -- "Chưa" --> C["Hoàn tất review/merge"]
  B -- "Rồi" --> D{"Provider/location đã nhận thay đổi?"}
  D -- "Chưa" --> E["Kiểm tra location, lịch provider, webhook và log"]
  D -- "Rồi" --> F{"Processing có lỗi?"}
  F -- "Có" --> G["Sửa schema, ref, policy hoặc processor"]
  F -- "Không" --> H{"Final entity API đã mới?"}
  H -- "Chưa" --> I["Kiểm tra stitching và trạng thái Catalog"]
  H -- "Rồi" --> J{"UI đã mới?"}
  J -- "Chưa" --> K["Kiểm tra cache và truy vấn frontend/plugin"]
  J -- "Rồi" --> L["Xác nhận thay đổi có hiệu lực"]
```

Đường điều tra này giúp tách biệt lỗi ở nguồn, lỗi đồng bộ, lỗi processing và lỗi hiển thị. Chỉ nên kết luận thay đổi có hiệu lực khi final entity trong Catalog API phản ánh dữ liệu mong đợi.

## 10. Theo dõi thời gian cập nhật và độ tin cậy

Với portal được dùng rộng rãi, nhóm Platform Engineering nên đo thời gian từ lúc thay đổi được merge đến lúc final entity phản ánh thay đổi.

Một cách đo:

1. Ghi commit SHA và thời điểm merge (T0).
2. Ghi thời điểm provider/location phát hiện hoặc phát raw entity (T1), nếu integration có cung cấp event/log.
3. Ghi thời điểm processing/stitching hoàn tất hoặc thời điểm API lần đầu trả dữ liệu mới (T2/T3).
4. Tính độ trễ tổng `T3 - T0`; phân tích riêng độ trễ provider và độ trễ processing khi có dữ liệu.
5. Theo dõi phân vị p50/p95, tỷ lệ cập nhật thành công, processing error và số entity stale quá ngưỡng nội bộ.

Không phải mọi provider đều cung cấp timestamp chi tiết cho từng mốc. Nếu chưa có, có thể bắt đầu bằng cách so sánh thời điểm merge với lần đầu Catalog API trả giá trị mới, sau đó bổ sung observability cho provider và backend.

Không đặt một SLA chung trước khi đo tải và cấu hình. `processingInterval`, `stitchingStrategy.pollingInterval`, lịch provider, rate limit của Git và kích thước Catalog đều ảnh hưởng tới thời gian thực tế. Giảm interval quá thấp có thể làm tăng tải hoặc chạm rate limit mà không giải quyết được nút thắt ở provider.

## 11. Bài thực hành

**Bối cảnh:** Component `invoice-api` đang có owner là `team-billing`, lifecycle `production` và phụ thuộc `invoice-db`. Nhóm quyết định chuyển owner sang `team-finance`, đổi mô tả và bổ sung quan hệ tới API `customer-api`.

**Yêu cầu:**

1. Viết phần `spec` trước và sau khi cập nhật trong `catalog-info.yaml`.
2. Liệt kê các kiểm tra cần thực hiện trước khi tạo pull request.
3. Vẽ hoặc mô tả mốc T0, T1, T2, T3 từ merge đến final entity.
4. Viết request `POST /api/catalog/refresh` với entity ref chính xác.
5. Viết request `GET /api/catalog/entities/by-name/component/default/invoice-api` và chỉ ra các trường cần so sánh.
6. Mô tả cách xử lý nếu owner mới đã xuất hiện trong `spec` nhưng relation chưa cập nhật.
7. Đề xuất metric để đo p95 thời gian từ merge tới khi Catalog API trả dữ liệu mới.

**Tiêu chí hoàn thành:** người học xác định đúng nguồn có thẩm quyền, không sửa final entity trực tiếp, phân biệt refresh request với refresh completion, và có bằng chứng từ Catalog API trước khi thông báo thay đổi đã có hiệu lực.

## 12. Câu hỏi tự kiểm tra

1. Vì sao merge pull request chưa đủ để kết luận entity đã cập nhật trong Catalog?
2. Entity provider khác processing loop ở trách nhiệm nào?
3. `catalog.processingInterval` có điều khiển lịch quét của mọi provider không?
4. `POST /refresh` có đảm bảo final entity đã mới ngay khi trả response không?
5. Vì sao cần đọc final entity từ Catalog API sau khi yêu cầu refresh?
6. Thay đổi `metadata.name` khác gì thay đổi `metadata.title`?
7. Vì sao không nên xóa entity đang được location/provider duy trì bằng thao tác xóa trực tiếp?

**Gợi ý:** provider quyết định khi nào lấy và phát dữ liệu; processing xử lý raw entity; stitching tạo final entity; processing interval không thay lịch provider; refresh là yêu cầu xử lý; Catalog API trả final entity; name thuộc entity ref còn title là nhãn hiển thị; entity được nguồn sống phát ra có thể xuất hiện lại nếu xóa không đúng nguồn.

## Tài liệu tham khảo

- [Backstage – The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/) — ingestion, processing, stitching và thời điểm final entity xuất hiện.
- [Backstage – Software Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/) — đọc final entity, truy vấn theo entity ref, refresh và validate.
- [Backstage – Refresh Entity API](https://backstage.io/docs/features/software-catalog/api/refresh-entity/) — yêu cầu refresh một entity bằng `entityRef`.
- [Backstage – Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/) — location, provider, processing interval và stitching strategy.
- [Backstage – External Integrations](https://backstage.io/docs/features/software-catalog/external-integrations/) — lựa chọn entity provider, processor và incremental provider.
- [Backstage – Update a Component](https://backstage.io/docs/next/getting-started/update-a-component/) — sửa `catalog-info.yaml` và cập nhật component qua Git.

Ví dụ trong bài là luồng tham khảo. Cơ chế phát hiện thay đổi, lịch provider, quyền API và thời gian đồng bộ cần được xác minh theo provider, phiên bản Backstage và cấu hình thực tế của tổ chức.
