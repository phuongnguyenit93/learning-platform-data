# Khai báo catalog locations tĩnh trong Backstage

## 1. Catalog location là gì?

Software Catalog cần biết **đọc entity descriptor từ đâu** trước khi có thể hiển thị Component, API, Resource, System, Domain, Group hoặc User. Một *catalog location* là địa chỉ nguồn mà Catalog có thể truy cập để đọc một hoặc nhiều descriptor theo định dạng được hỗ trợ.

Trong Backstage, có thể khai báo nguồn này ngay trong cấu hình backend bằng `catalog.locations`. Các location được khai báo như vậy được gọi là **static locations** vì chúng là một phần của cấu hình triển khai. Khi backend khởi động với cấu hình đó, Catalog đăng ký và bắt đầu xử lý các nguồn được chỉ định.

Trong module **DEVOPS_BACKSTAGE**, static locations hữu ích để bootstrap metadata nền tảng như các Group, Domain, System và những Component cốt lõi của developer portal. Khi Catalog ingest đúng nguồn, các trang entity có thể hiển thị ownership, quan hệ hệ thống, API, Resource và liên kết TechDocs. Software Templates và plugin DevOps sau đó có thể dựa vào cùng mô hình metadata.

Một location không phải chính entity, cũng không phải URL của trang Catalog trên trình duyệt. Nó là **điểm đầu vào của quá trình ingestion**: địa chỉ file hoặc URL chứa entity descriptor, hoặc một `Location` entity mô tả các descriptor khác cần đọc.

## 2. Khai báo static locations trong app-config.yaml

Các static locations thường được khai báo trong phần `catalog.locations` của `app-config.yaml` mà backend sử dụng:

```yaml
catalog:
  locations:
    - type: url
      target: https://raw.githubusercontent.com/acme/platform-catalog/main/components/payments-api/catalog-info.yaml

    - type: url
      target: https://raw.githubusercontent.com/acme/platform-catalog/main/org/platform-team.yaml
```

Mỗi phần tử có hai thuộc tính cơ bản:

| Thuộc tính | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `type` | Loại location reader được sử dụng | `url`, `file` |
| `target` | URL hoặc đường dẫn nguồn mà backend cần đọc | URL file YAML, đường dẫn file local |

Với `type: url`, `target` trỏ tới tài nguyên có thể đọc qua cơ chế URL reader của Backstage. Nguồn có thể là file YAML công khai hoặc một URL thuộc hệ thống Git được tích hợp. Với `type: file`, `target` trỏ tới file trên filesystem mà tiến trình backend có quyền đọc.

Ví dụ `raw.githubusercontent.com` ở trên là URL file thô để minh họa. Với GitHub private repository, cần cấu hình tích hợp GitHub và credential đọc repository phù hợp ở backend. Không đưa token vào URL hoặc commit token trong `app-config.yaml`.

### Đặt static locations ở đâu?

`catalog.locations` là cấu hình của Catalog backend. Nếu repository sử dụng cấu trúc Backstage phổ biến với `packages/backend`, hãy đặt cấu hình trong tệp cấu hình mà backend thực sự nạp, thường là `app-config.yaml` ở root và các tệp override theo môi trường. Không đặt cấu hình này trong một file chỉ frontend đọc rồi kỳ vọng backend tự nhận được.

Khi thay đổi danh sách static locations trong môi trường đã triển khai, cần đưa cấu hình mới tới backend và thực hiện rollout/restart theo quy trình vận hành để tiến trình nạp lại cấu hình. Đảm bảo các instance backend cùng dùng cấu hình nhất quán.

## 3. Trỏ trực tiếp tới một entity descriptor

Nếu một file YAML chỉ chứa một entity, static location có thể trỏ thẳng tới file đó. Ví dụ file `catalog-info.yaml` của Component:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: API xử lý thanh toán
spec:
  type: service
  lifecycle: production
  owner: group:default/platform-team
```

Khai báo location:

```yaml
catalog:
  locations:
    - type: url
      target: https://raw.githubusercontent.com/acme/payments-api/main/catalog-info.yaml
```

Catalog đọc descriptor, kiểm tra cấu trúc và xử lý entity `Component` theo pipeline ingestion đã cấu hình. Để quan hệ owner được phân giải, entity `Group` `group:default/platform-team` cũng cần được Catalog nhận diện từ một nguồn hợp lệ.

Đối với file local trong môi trường phát triển, có thể dùng `type: file`:

```yaml
catalog:
  locations:
    - type: file
      target: ../../examples/catalog-info.yaml
```

Đường dẫn ở đây chỉ là ví dụ; phải điều chỉnh theo filesystem và cách tiến trình backend chạy trong repository/container. Backend cần đọc được file ở đúng đường dẫn. Đường dẫn tồn tại trên máy lập trình viên không có nghĩa nó tồn tại bên trong container production.

`file` location phù hợp cho fixture, ví dụ local hoặc một số nguồn file được triển khai cùng backend. Với metadata tổ chức cần quản lý lâu dài, nguồn Git hoặc kho catalog có kiểm soát thường dễ review và audit hơn.

## 4. Dùng Location entity để gom nhiều descriptor

Khi một repository chứa nhiều entity descriptor, không nhất thiết phải thêm từng URL vào `app-config.yaml`. Có thể tạo một **Location entity** làm manifest liệt kê các target cần Catalog đọc.

Ví dụ file `org-catalog.yaml`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Location
metadata:
  name: commerce-catalog
  description: Danh sách entity của Commerce Platform
spec:
  type: url
  targets:
    - ./groups/commerce-team.yaml
    - ./systems/commerce-platform.yaml
    - ./components/storefront/catalog-info.yaml
    - ./components/checkout-api/catalog-info.yaml
    - ./apis/checkout-http.yaml
    - ./resources/payments-db.yaml
```

Static location chỉ cần trỏ tới manifest này:

```yaml
catalog:
  locations:
    - type: url
      target: https://raw.githubusercontent.com/acme/platform-catalog/main/org-catalog.yaml
```

Backstage xử lý entity `Location`, sau đó đọc các target được liệt kê trong `spec.targets`. Với URL tương đối, các target được phân giải theo nguồn Location chứa chúng. Điều này giúp repository có thể tổ chức descriptor theo thư mục mà vẫn duy trì một điểm đăng ký gốc.

`Location` entity cũng là một entity trong Catalog. Vì vậy, nếu cấu hình rule giới hạn loại entity được phép đọc, cần cho phép `Location` khi static target là một Location descriptor; đồng thời cho phép các kind thực tế mà các target bên dưới chứa.

### Static location và Location entity khác nhau thế nào?

| Khái niệm | Được khai báo ở đâu? | Vai trò |
| --- | --- | --- |
| Static location | `catalog.locations` trong cấu hình backend | Đăng ký một nguồn đầu vào cố định khi backend chạy |
| `Location` entity | File YAML có `kind: Location` | Liệt kê một hoặc nhiều target descriptor khác |
| Entity nghiệp vụ | File YAML có `kind: Component`, `API`, `Group`, ... | Mô tả phần mềm, tổ chức hoặc tài nguyên được Catalog quản lý |

Có thể hình dung `catalog.locations` là danh sách điểm khởi đầu, `Location` entity là danh sách nguồn con và các entity nghiệp vụ là dữ liệu cuối cùng được ingest.

## 5. Giới hạn loại entity được ingest bằng rules

Một static location có thể khai báo `rules` để giới hạn các kind được phép đọc từ nguồn đó. Ví dụ, nguồn catalog của tổ chức có Group, System, Component, API và Resource:

```yaml
catalog:
  locations:
    - type: url
      target: https://raw.githubusercontent.com/acme/platform-catalog/main/org-catalog.yaml
      rules:
        - allow:
            - Location
            - Group
            - User
            - Domain
            - System
            - Component
            - API
            - Resource
```

Danh sách `allow` cần phù hợp với các descriptor thực sự có trong nguồn. Không mở rộng allowlist theo kiểu sao chép mọi kind có thể có nếu repository không sử dụng chúng. Nếu nguồn không có `Location` entity thì không cần cho phép kind đó chỉ vì ví dụ có dùng.

Rules giúp kiểm soát loại entity được chấp nhận từ location; chúng không thay thế xác thực URL, quyền truy cập repository hoặc kiểm tra quyền người dùng. Một nguồn đáng tin cậy vẫn cần được quản lý qua review và kiểm soát truy cập.

## 6. Chọn nguồn URL và tích hợp Git phù hợp

Đối với nguồn đặt trong Git, URL phải trỏ tới nội dung mà backend có thể đọc. Có thể dùng URL file thô hoặc URL repository được URL reader tích hợp hỗ trợ. Không dùng URL trang giao diện web tùy tiện nếu reader không hỗ trợ cách định dạng đó.

Ví dụ cấu hình tích hợp GitHub và static location:

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}

catalog:
  locations:
    - type: url
      target: https://github.com/acme/platform-catalog/blob/main/org-catalog.yaml
```

Đây là ví dụ minh họa cho GitHub integration. `GITHUB_TOKEN` phải được cấp từ secret manager hoặc biến môi trường của backend và chỉ có quyền đọc repository cần thiết. Tùy phiên bản và URL reader, định dạng URL GitHub cụ thể được hỗ trợ có thể khác nhau; hãy dùng quy ước URL reader của phiên bản Backstage trong repository.

Khi chọn nguồn Git, cần quan tâm:

- Branch hoặc ref nào là nguồn chính thức, ví dụ `main` hoặc một nhánh phát hành.
- Ai được quyền sửa descriptor và ai review thay đổi metadata owner/lifecycle.
- URL có ổn định khi repository đổi tên hoặc di chuyển không.
- Token có quyền đọc tối thiểu và được xoay vòng như thế nào.
- Backend có thể truy cập Git host qua network/proxy của môi trường triển khai không.

Static location trỏ tới một ref thay đổi theo commit của branch có thể nhận nội dung mới sau khi Catalog refresh theo cơ chế của backend. Đối với quy trình phát hành nghiêm ngặt, cần xác định rõ branch/ref và cách xác nhận ingestion sau mỗi thay đổi.

## 7. Quy trình ingestion từ location tới entity

Khai báo một location mới chỉ khởi tạo nguồn dữ liệu. Catalog còn phải đọc, phân tích và xử lý descriptor trước khi entity có thể được truy vấn.

```mermaid
flowchart TD
    A[Backend nạp app-config.yaml] --> B[Đăng ký static catalog location]
    B --> C[Location reader đọc URL hoặc file]
    C --> D[Phân tích YAML và xác định entity kind]
    D --> E[Validate và chạy entity processors]
    E --> F[Stitch relations và metadata]
    F --> G[Lưu entity vào Catalog database]
    G --> H[Frontend Catalog hiển thị entity]
    C -->|Lỗi đọc| X[Ingestion error]
    D -->|YAML hoặc schema sai| X
    E -->|Processor hoặc policy fail| X
```

Ở mức khái quát, quy trình gồm các giai đoạn:

1. **Registration:** backend đăng ký location theo cấu hình.
2. **Read:** URL/file reader truy xuất nội dung nguồn.
3. **Parse:** nội dung YAML được phân tích thành entity descriptor.
4. **Validate/process:** Catalog xác minh cấu trúc và chạy các processor để chuẩn hóa, làm giàu hoặc áp dụng quy tắc.
5. **Stitch relations:** các quan hệ như `ownedBy`, `partOf`, `dependsOn` được tạo từ reference.
6. **Persist and query:** entity được lưu trong Catalog backend và cung cấp cho frontend qua Catalog API.

Vì thế, việc nhìn thấy location đã đăng ký không đồng nghĩa mọi entity bên dưới đều đã được ingest thành công. Cần kiểm tra trạng thái ingestion và entity thực tế.

## 8. Tổ chức repository catalog cho nhiều nhóm

Với portal lớn, có thể dành một repository catalog tập trung cho Group, Domain, System và các metadata dùng chung, trong khi từng service repository quản lý `catalog-info.yaml` của chính nó.

Ví dụ cấu trúc:

```text
platform-catalog/
├── org-catalog.yaml
├── groups/
│   ├── platform-team.yaml
│   └── commerce-team.yaml
├── domains/
│   └── commerce.yaml
├── systems/
│   └── commerce-platform.yaml
└── resources/
    └── shared-postgres.yaml

payments-api/
└── catalog-info.yaml

storefront/
└── catalog-info.yaml
```

Backend có thể khai báo static location tới `org-catalog.yaml` và các location gốc cần thiết. Service repository có thể được đăng ký theo quy trình khác như Scaffolder, discovery provider hoặc một location tĩnh bổ sung. Tránh đăng ký trùng cùng descriptor qua nhiều nguồn không có chủ đích, vì việc nhiều location cùng trỏ tới một entity có thể tạo ra lỗi ownership nguồn hoặc khó quản lý vòng đời.

Một nguyên tắc hữu ích là xác định **source of truth** cho từng nhóm metadata:

- Nhóm tổ chức và Domain/System dùng chung có thể do platform team quản lý ở catalog repository.
- Component metadata có thể nằm cùng repository mã nguồn của service để owner cập nhật trong cùng thay đổi code.
- Metadata do hệ thống bên ngoài sở hữu có thể được đồng bộ qua provider thay vì sao chép thủ công.

Không có một cấu trúc repository duy nhất phù hợp cho mọi tổ chức. Quan trọng là người chịu trách nhiệm và quy trình cập nhật phải rõ ràng.

## 9. Static locations và các cách ingest khác

Static locations phù hợp với nguồn đã biết trước và được quản lý cùng cấu hình backend. Catalog cũng có các cách đăng ký/discovery khác tùy plugin và phiên bản.

| Cách nạp | Khi phù hợp | Đặc điểm |
| --- | --- | --- |
| Static `catalog.locations` | Nguồn bootstrap, metadata nền tảng, danh sách nguồn cố định | Thay đổi qua cấu hình backend và quy trình deploy |
| `Location` entity | Gom nhiều descriptor dưới một manifest | Một nguồn gốc có thể tham chiếu nhiều target |
| Đăng ký location qua API/Scaffolder | Người dùng tạo service mới và cần đăng ký metadata | Phù hợp luồng tự phục vụ có kiểm soát |
| Catalog entity provider/discovery | Đồng bộ entity từ Git, cloud hoặc hệ thống ngoài | Provider quản lý việc phát hiện và cập nhật nguồn theo cơ chế riêng |

Không nên thêm một static location mới cho mỗi service được tạo hàng ngày nếu danh sách đó cần thay đổi liên tục. Với quy trình self-service, Software Template có thể tạo repository và đăng ký `catalog-info.yaml` theo API/flow phù hợp; với số lượng repository lớn, provider/discovery có thể giảm thao tác quản lý từng URL.

Static location cũng không tự động quét toàn bộ Git organization. Nó chỉ đọc target được khai báo và những target mà Location entity tham chiếu. Nếu cần discovery repository theo pattern hoặc theo organization, hãy dùng cơ chế provider/discovery tương ứng thay vì giả định một URL gốc sẽ tự tìm mọi file.

## 10. Bảo mật và quản trị static locations

Một static location có thể khiến backend truy cập URL hoặc filesystem. Vì vậy, nguồn được khai báo phải được xem là một phần của bề mặt tin cậy của hệ thống.

- Chỉ thêm URL từ Git host hoặc domain đã được tổ chức phê duyệt; review thay đổi `catalog.locations` như thay đổi cấu hình hạ tầng.
- Tránh để người dùng không tin cậy tự điều khiển URL tùy ý cho backend fetch. Kiểm soát domain, network egress và URL reader integrations để giảm rủi ro truy cập tài nguyên nội bộ không mong muốn.
- Với private repository, dùng credential đọc tối thiểu và quản lý bằng secret store; không gắn token vào query string hoặc URL.
- Với `file` location, giới hạn path trong thư mục được phép, bảo đảm tiến trình backend chỉ đọc các file cần thiết và không trỏ tới file chứa secret.
- Chỉ cho phép các entity kind cần thiết qua `rules`; áp dụng ownership/review cho descriptor và quy trình thay đổi owner.
- Không ghi mật khẩu, token, private key hoặc dữ liệu cá nhân nhạy cảm trong entity metadata, annotations hay tags.
- Theo dõi ingestion error và thay đổi nguồn, nhưng log phải tránh ghi nội dung credential hoặc response nhạy cảm từ Git provider.

Catalog location rules kiểm soát loại entity được ingest; chúng không phải permission policy của portal. Người dùng có được xem hoặc thao tác dữ liệu nào còn phụ thuộc authentication, authorization và permission policy của Backstage cùng các plugin.

## 11. Lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| Location không được đăng ký | YAML config sai, cấu hình không được backend nạp hoặc sai vị trí `catalog.locations` | Kiểm tra config được dùng khi khởi động và log backend |
| URL trả `404` | Sai owner/repository/branch/path hoặc file đã bị di chuyển | Mở URL nguồn bằng quyền phù hợp, xác nhận file tồn tại và sửa target |
| URL trả `401`/`403` | Private repository hoặc token thiếu quyền đọc | Kiểm tra Git integration và quyền tối thiểu của token ở backend |
| File location không đọc được | Đường dẫn sai trong container hoặc user backend không có quyền | Kiểm tra path trong runtime và quyền filesystem |
| YAML đọc được nhưng entity không xuất hiện | Schema sai, kind không được allow hoặc processor báo lỗi | Xem ingestion error, sửa descriptor và location rules |
| Location entity không nạp các target con | `spec.targets` sai đường dẫn hoặc target tương đối được tính từ nguồn khác | Kiểm tra base URL/path và quyền đọc từng target |
| Component xuất hiện nhưng owner relation trống | Group/User chưa được ingest hoặc reference sai | Đăng ký entity owner và sửa `spec.owner` |
| Thêm location nhưng Catalog vẫn hiển thị dữ liệu cũ | Backend chưa nạp config mới hoặc ingestion/refresh chưa hoàn tất | Kiểm tra rollout, log và trạng thái refresh của Catalog |
| Cùng entity xuất hiện từ nhiều nguồn | Nhiều location/provider trỏ tới cùng descriptor | Chọn source of truth và loại bỏ đăng ký trùng không cần thiết |
| Static location trỏ tới repo nhưng không tìm thấy mọi file | Static location không tự quét toàn organization | Liệt kê target bằng Location entity hoặc dùng provider/discovery |

Khi điều tra, nên kiểm tra theo thứ tự: **cấu hình đã được nạp → location đã đăng ký → reader truy cập nguồn → descriptor parse/validate → entity được lưu → relation được stitch**. Thứ tự này giúp khoanh vùng đúng lớp gây lỗi.

## 12. Thực hành khai báo static locations

Thực hành trong một Backstage development environment hoặc repository thử nghiệm:

1. Tạo repository catalog thử nghiệm với một Group, một System và một Component descriptor.
2. Đặt các descriptor trong các thư mục riêng và tạo `org-catalog.yaml` có `kind: Location` tham chiếu tới từng file.
3. Thêm một static location `type: url` trong `catalog.locations` trỏ tới `org-catalog.yaml`.
4. Nếu dùng private repository, cấu hình Git integration bằng credential thử nghiệm có quyền đọc; không đưa token vào file YAML.
5. Khởi động/rollout backend để nạp cấu hình và quan sát log đăng ký location.
6. Mở Catalog, tìm Group, System và Component; xác minh `spec.owner`, `spec.system` và các relations.
7. Thử giới hạn `rules` để chỉ cho phép các kind cần thiết; kiểm tra kết quả với một descriptor có kind ngoài allowlist.
8. Thử đổi một target sang đường dẫn sai để quan sát ingestion error, sau đó khôi phục target đúng.
9. Kiểm tra trạng thái Git và xác nhận không có secret hoặc file local nhạy cảm bị commit.

Ví dụ cấu hình thực hành:

```yaml
catalog:
  locations:
    - type: url
      target: https://raw.githubusercontent.com/acme/platform-catalog/main/org-catalog.yaml
      rules:
        - allow: [Location, Group, System, Component]
```

Ví dụ trên chỉ allow các kind được sử dụng trong bài thực hành. Nếu manifest có API, Resource, Domain hoặc User, hãy bổ sung đúng các kind đó vào allowlist.

Ghi nhận kết quả:

| Hạng mục | Kết quả cần xác nhận | Ghi nhận |
| --- | --- | --- |
| Static location | Backend đăng ký đúng URL/file | ... |
| Location entity | Các target con được đọc | ... |
| Entity ingestion | Group, System, Component xuất hiện trong Catalog | ... |
| Relations | Owner và System được phân giải | ... |
| Rules | Kind ngoài allowlist bị từ chối theo cấu hình | ... |
| Bảo mật | Token không xuất hiện trong Git hoặc log | ... |

## 13. Checklist và tiêu chí hoàn thành

Trước khi dùng static locations trong môi trường thật, hãy xác nhận:

- [ ] `catalog.locations` nằm trong cấu hình backend thực sự được nạp.
- [ ] Mỗi location khai báo đúng `type` và `target`.
- [ ] URL trỏ tới file có thể đọc; file location tồn tại trong filesystem runtime của backend.
- [ ] Nguồn private repository được truy cập qua Git integration/credential backend phù hợp.
- [ ] Location entity được dùng khi cần gom nhiều descriptor và các target được phân giải đúng.
- [ ] `rules` cho phép đúng các entity kind cần ingest, bao gồm `Location` khi nguồn là Location descriptor.
- [ ] Entity owner, System, API và Resource mà Component tham chiếu cũng được ingest.
- [ ] Không có nhiều nguồn đăng ký cùng một entity ngoài chủ đích.
- [ ] Ingestion errors được kiểm tra sau khi thêm hoặc thay đổi nguồn.
- [ ] URL/path, network egress, file permission và secret được quản lý theo chính sách bảo mật.
- [ ] Thay đổi cấu hình static location đi qua review và quy trình deploy/rollout của backend.

Người học hoàn thành chủ đề **Nạp dữ liệu — Khai báo catalog locations tĩnh** khi có thể thêm một nguồn URL/file vào `catalog.locations`, dùng `Location` entity để tổ chức nhiều descriptor, cấu hình rules phù hợp và xác minh entity cùng relations đã xuất hiện trong Catalog. Đây là bước bootstrap quan trọng để **DEVOPS_BACKSTAGE** duy trì một Software Catalog có nguồn dữ liệu rõ ràng, ownership đáng tin cậy và tích hợp tốt với Software Templates, TechDocs cùng các công cụ DevOps.
