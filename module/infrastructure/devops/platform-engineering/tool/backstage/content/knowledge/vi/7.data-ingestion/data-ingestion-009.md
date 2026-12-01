# Kiểm tra quyền đọc URL và nguồn nội dung được phép tải trong Backstage

## 1. Vì sao backend cần giới hạn nguồn được phép đọc?

Backstage backend thường phải tải nội dung từ những hệ thống bên ngoài để xử lý Catalog entity, tài liệu API, metadata và các tệp được tham chiếu trong descriptor. Ví dụ, một `catalog-info.yaml` có thể nằm trong Git repository; một API entity có thể lấy OpenAPI definition từ URL; một placeholder `$text`, `$json` hoặc `$yaml` có thể yêu cầu backend tải nội dung từ một nguồn khác.

Khả năng đọc URL này giúp **Software Catalog** kết nối nhiều nguồn dữ liệu, nhưng cũng tạo ra một ranh giới bảo mật quan trọng: request được thực hiện từ máy chủ Backstage, nơi có thể truy cập mạng nội bộ, dịch vụ cloud, database proxy hoặc các endpoint chứa thông tin nhạy cảm. Nếu người dùng hoặc dữ liệu không tin cậy có thể khiến backend đọc URL tùy ý, hệ thống có nguy cơ bị lạm dụng để truy cập tài nguyên mà người dùng không thể truy cập trực tiếp.

Trong module **DEVOPS_BACKSTAGE**, Catalog là nền tảng cho metadata sở hữu, Software Templates, TechDocs và các tích hợp DevOps. Backend cần đọc đúng nguồn catalog và tài liệu được tổ chức phê duyệt, đồng thời giới hạn những đích mạng có thể được truy cập bằng credential của backend.

Backstage cung cấp cấu hình `backend.reading.allow` để khai báo các host và đường dẫn mà URL reader mặc định được phép đọc. Đây là **allowlist nguồn đọc ở backend**, không phải danh sách entity được phép ingest và cũng không phải permission của từng người dùng.

## 2. Phân biệt ba lớp kiểm soát

Khi một URL được dùng trong Catalog, cần xác định lớp nào đang kiểm soát nó:

| Cơ chế | Cấu hình | Kiểm soát điều gì? |
| --- | --- | --- |
| URL reader allowlist | `backend.reading.allow` | Host/path mà backend được phép tải nội dung qua generic URL reader |
| Catalog entity rules | `catalog.rules` hoặc `catalog.locations[].rules` | Kind entity được phép ingest từ nguồn Catalog |
| Backstage permission system | Permission policy và permission của plugin | Người dùng nào được thực hiện một hành động Catalog/API cụ thể |

Ví dụ: `backend.reading.allow` có thể cho phép backend đọc `catalog.example.com/backstage/org.yaml`. Catalog rules quyết định descriptor trong file đó có thể đưa `Group`, `Component` hay `Template` vào Catalog hay không. Permission policy quyết định người dùng có được gọi một API như location analysis hay thực hiện thao tác Catalog được bảo vệ hay không.

Ba cơ chế này bổ sung cho nhau. Cho phép một host không có nghĩa mọi entity từ host đó đều hợp lệ; cho phép một kind entity không có nghĩa backend được tải URL bất kỳ; và đăng nhập thành công không tự cấp quyền cho mọi hành động.

## 3. Cấu hình `backend.reading.allow`

Allowlist được khai báo trong phần `backend.reading` của cấu hình ứng dụng mà backend sử dụng:

```yaml
backend:
  reading:
    allow:
      - host: catalog.example.com
      - host: '*.docs.example.org'
```

Mỗi phần tử khai báo một host được phép. `host` có thể là hostname cụ thể hoặc wildcard cho subdomain theo cú pháp được hỗ trợ. Ví dụ `*.docs.example.org` là dạng wildcard subdomain; các mẫu wildcard ở giữa hostname như `prod.*.example.org` không hợp lệ.

Với hostname cụ thể, chỉ thêm host mà backend thực sự cần đọc. Tránh thêm domain quá rộng hoặc wildcard bao phủ nhiều hệ thống không cùng mức độ tin cậy. Allowlist nên phản ánh nguồn nội dung có chủ sở hữu và mục đích rõ ràng, ví dụ kho catalog nội bộ, máy chủ schema hoặc domain tài liệu đã được duyệt.

### Giới hạn đường dẫn bằng `paths`

Có thể giới hạn thêm các path được phép trên một host:

```yaml
backend:
  reading:
    allow:
      - host: catalog.example.com
        paths:
          - /backstage/
      - host: schemas.example.net
        paths:
          - /openapi/
          - /asyncapi/
```

Với cấu hình này, backend chỉ được generic URL reader đọc các đường dẫn thuộc vùng `/backstage/` trên `catalog.example.com`, và `/openapi/` hoặc `/asyncapi/` trên `schemas.example.net`. Path được so khớp theo ranh giới segment: `/openapi/` bao phủ chính path đó và các path con, không nên hiểu nó là chuỗi prefix tùy ý khớp cả `/openapi-malicious/`. Nếu bỏ `paths`, tất cả path trên host đã cho phép có thể được đọc.

Ví dụ minh họa:

| URL | Kết quả với rule `host: catalog.example.com`, `paths: ['/backstage/']` |
| --- | --- |
| `https://catalog.example.com/backstage/org.yaml` | Được phép theo host/path |
| `https://catalog.example.com/backstage/groups/team.yaml` | Được phép theo host/path |
| `https://catalog.example.com/openapi/schema.yaml` | Bị từ chối vì path không nằm trong allowlist |
| `https://other.example.com/backstage/org.yaml` | Bị từ chối vì host không khớp |

Quy tắc host/path chỉ quyết định URL có thuộc phạm vi đọc được cấu hình hay không. Kết nối còn có thể thất bại vì DNS, TLS, network egress, authentication, response status hoặc nội dung không hợp lệ.

## 4. Tích hợp nguồn chuẩn và generic URL reader

Backstage có các integration reader cho những nền tảng source control quen thuộc, chẳng hạn GitHub, GitLab hoặc Azure DevOps. Khi integration tương ứng được cấu hình, reader có thể hiểu URL của nền tảng đó và sử dụng credential được cấp ở backend để đọc nội dung private repository.

Ví dụ cấu hình GitHub integration:

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
```

`GITHUB_TOKEN` cần được cấp từ secret manager hoặc môi trường chạy backend, với quyền đọc tối thiểu đối với repository cần thiết. Không đặt token trong URL, `catalog-info.yaml`, annotations hoặc frontend configuration.

`backend.reading.allow` chủ yếu dùng để cho phép các URL nằm ngoài những integration point mà Backstage đã biết, ví dụ một domain schema nội bộ hoặc một máy chủ tài liệu riêng. Khi dùng generic reader cho nguồn như vậy, cần khai báo host/path tương ứng trong allowlist.

Không nên thêm mọi host tích hợp vào `backend.reading.allow` theo thói quen. Hãy dùng integration reader phù hợp cho nguồn có hỗ trợ tích hợp và chỉ mở allowlist cho những nguồn generic thực sự cần thiết. Đồng thời, không giả định một URL chỉ vì nằm trong GitHub/GitLab sẽ tự động được đọc: URL phải thuộc định dạng mà reader tích hợp hỗ trợ, backend phải có quyền truy cập và network phải thông suốt.

## 5. Những nơi URL reader được sử dụng

URL reader không chỉ phục vụ `catalog.locations`. Một số chức năng khác của Backstage cũng có thể yêu cầu backend tải nội dung từ URL.

### Static catalog location

```yaml
catalog:
  locations:
    - type: url
      target: https://catalog.example.com/backstage/org.yaml
```

Backend đọc file YAML tại URL để tìm các entity descriptor hoặc một `Location` entity liệt kê các target con. URL phải được reader tương ứng hỗ trợ và thuộc phạm vi nguồn được phép.

### Placeholder trong entity descriptor

Descriptor có thể tham chiếu nội dung ngoài bằng `$text`, `$json` hoặc `$yaml`. Ví dụ:

```yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-http
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments-team
  definition:
    $text: https://schemas.example.net/openapi/payments.yaml
```

Ở đây, Catalog cần tải file OpenAPI để thay thế placeholder trong entity. Nếu URL không thuộc integration reader đã cấu hình hoặc host/path không được allow, bước đọc sẽ thất bại. Quy tắc allowlist cần tính tới cả URL gốc lẫn những URL tham chiếu mà descriptor có thể kéo theo.

### Những plugin backend khác

TechDocs hoặc plugin nội bộ cũng có thể dùng `UrlReaderService` để tải nội dung nguồn. Khi đánh giá một plugin, cần xác định nó dùng integration reader nào, generic URL reader nào và cấu hình host/path nào đang áp dụng. Không nên giả định giới hạn chỉ được áp dụng cho Catalog.

## 6. Phân biệt URL source và file source

`backend.reading.allow` kiểm soát các URL được đọc qua generic URL reader. Với `type: file`, backend đọc file từ filesystem; việc cho phép URL không quyết định quyền đọc file local.

Ví dụ file location trong môi trường phát triển:

```yaml
catalog:
  locations:
    - type: file
      target: ../../examples/catalog-info.yaml
```

Đường dẫn tương đối được phân giải theo working directory/runtime của backend. Vì vậy, một file tồn tại trên máy developer có thể không tồn tại trong container. Cần giới hạn thư mục được mount, quyền đọc của user chạy backend và không để location trỏ tới file cấu hình hoặc secret.

File location phù hợp chủ yếu cho local development, test và dữ liệu ví dụ. Với dữ liệu production, ưu tiên nguồn Git hoặc kho nội dung được quản trị có audit trail, trừ khi kiến trúc triển khai có lý do rõ ràng để dùng filesystem.

## 7. Ví dụ allowlist hoàn chỉnh cho portal nội bộ

Giả sử portal cần đọc metadata từ một kho catalog nội bộ và OpenAPI definitions từ một máy chủ schema. Cấu hình có thể như sau:

```yaml
backend:
  reading:
    allow:
      - host: catalog.example.com
        paths:
          - /backstage/
      - host: schemas.example.net
        paths:
          - /openapi/

integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}

catalog:
  locations:
    - type: url
      target: https://catalog.example.com/backstage/org-catalog.yaml
```

Trong ví dụ này:

- Generic reader được phép đọc các file trong vùng `/backstage/` của `catalog.example.com`.
- Generic reader được phép đọc OpenAPI definitions trong vùng `/openapi/` của `schemas.example.net`.
- GitHub URL được xử lý qua integration reader đã cấu hình; token chỉ tồn tại trong môi trường backend.
- Catalog location khai báo một nguồn cụ thể để ingest. Allowlist không tự đăng ký location và không tự quét các repository khác.

Trong production, nên quản lý allowlist như cấu hình hạ tầng: review thay đổi, kiểm soát người có quyền chỉnh sửa và deploy cùng quy trình backend. Một wildcard rộng có thể vô tình cho phép nhiều host mà đội vận hành không dự định tin cậy.

## 8. Allowlist không phải quyền đọc theo từng người dùng

Đây là điểm bảo mật quan trọng nhất của chủ đề. `UrlReaderService` hoạt động trong **service context của backend**. Reader sử dụng khả năng truy cập và credential được cấu hình cho backend, không tự động thay mặt người dùng cuối để kiểm tra quyền đọc ở Git provider hoặc hệ thống nội dung.

Ví dụ: người dùng A không có quyền vào một private repository. Nhưng Backstage backend có GitHub token được phép đọc repository đó. Nếu một chức năng cho phép A kích hoạt quá trình phân giải placeholder từ repository private, backend có thể tải nội dung bằng credential của chính nó. Việc URL thuộc allowlist không chứng minh A được phép xem nội dung đó.

Do đó:

- Không coi `backend.reading.allow` là permission policy.
- Không cho phép người dùng không tin cậy tự do cung cấp descriptor hoặc URL để backend đọc bằng credential có quyền cao.
- Đánh giá những tính năng dùng placeholder `$text`, `$json`, `$yaml` và các API location analysis; nội dung được đọc có thể vượt quá quyền trực tiếp của người dùng.
- Nếu không chấp nhận mô hình service-context này, cân nhắc vô hiệu hóa hoặc thay thế resolver/placeholder processor liên quan bằng cơ chế có kiểm tra quyền phù hợp.
- Cấp credential chỉ đọc và giới hạn repository/organization mà backend cần truy cập.

Khi permission system được bật, endpoint Catalog location analysis yêu cầu quyền `catalog.location.analyze`. Chỉ cấp quyền này cho người dùng được phép kiểm tra các nguồn tương ứng. Tuy nhiên, quyền gọi endpoint analysis vẫn không biến `UrlReaderService` thành cơ chế delegated user authorization; cần quản lý cả hai lớp.

## 9. Phân biệt allowlist URL với Catalog rules

Catalog rules giới hạn **kind entity** được ingest. Theo cấu hình mặc định được tài liệu Backstage mô tả, Catalog cho phép các kind `Component`, `API` và `Location`; muốn ingest `Group`, `User`, `System`, `Domain` hoặc `Template` thì cần cấu hình rules phù hợp.

Ví dụ:

```yaml
catalog:
  rules:
    - allow: [Component, API, Location]

  locations:
    - type: url
      target: https://catalog.example.com/backstage/org.yaml
      rules:
        - allow: [Group, System, Domain]
```

Rule toàn cục cho phép các kind phổ biến từ các location; rule riêng của location cho phép thêm các kind tổ chức từ nguồn `org.yaml`. Nếu khai báo `catalog.rules`, cấu hình mới thay thế giá trị mặc định, vì vậy cần giữ lại các kind mặc định mà hệ thống vẫn cần ingest.

Hai lớp hoạt động độc lập:

| Tình huống | Kết quả |
| --- | --- |
| Host bị chặn bởi `backend.reading.allow` | Backend không tải được URL qua generic reader, dù Catalog rules có cho phép `Component` |
| Host được phép nhưng kind bị Catalog rules từ chối | Nội dung có thể được tải, nhưng entity không được ingest |
| Host và kind đều được phép | Ingestion vẫn cần qua parse, validation và các processor khác |
| User không có permission gọi endpoint được bảo vệ | Request bị từ chối ở permission layer, độc lập với host allowlist |

## 10. Rủi ro SSRF và cách phòng vệ

**Server-Side Request Forgery (SSRF)** xảy ra khi một attacker khiến backend gửi request tới đích mà backend có thể truy cập nhưng attacker không được phép truy cập trực tiếp. URL reader là một bề mặt cần kiểm soát vì backend có thể nằm trong network nội bộ và có credential tới hệ thống bên ngoài.

Các biện pháp phòng vệ:

1. **Allowlist tối thiểu:** chỉ khai báo host thật sự cần thiết; thêm `paths` để thu hẹp vùng URL.
2. **Không cho phép endpoint nhạy cảm:** không đưa cloud instance metadata endpoints, localhost, địa chỉ nội bộ hoặc management endpoint vào allowlist nếu không có yêu cầu đặc biệt và kiểm soát chặt.
3. **Kiểm soát redirect:** chỉ tin cậy host không có open redirect; kiểm tra redirect chain phải tuân thủ allowlist theo phiên bản URL reader đang dùng.
4. **Network egress:** dùng firewall, proxy hoặc network policy để backend không thể kết nối tới các subnet và service nhạy cảm ngoài nhu cầu.
5. **Nguồn có kiểm soát:** ưu tiên Git host/kho nội dung do tổ chức quản lý, có audit trail và quy trình review.
6. **Credential tối thiểu:** URL reader không nên được cấp token quản trị toàn tổ chức nếu chỉ cần đọc một vài repository.
7. **Theo dõi và cập nhật dependency:** giữ `@backstage/backend-defaults` cùng các package Backstage ở phiên bản đã vá bảo mật.

### Lưu ý về lỗ hổng redirect của URL reader

Ngày 21-01-2026, Backstage công bố advisory GHSA-q2x5-4xjx-c6p9 về khả năng SSRF trong `FetchUrlReader`: một host được allowlist nhưng có open redirect có thể chuyển request tới URL nội bộ hoặc nhạy cảm ngoài allowlist ở các phiên bản bị ảnh hưởng. Các phiên bản vá được công bố gồm `@backstage/backend-defaults` 0.12.2, 0.13.2, 0.14.1 và 0.15.0. Đây là các mức vá tương ứng với những nhánh phiên bản được advisory nêu, không phải một phép so sánh số phiên bản chung cho mọi nhánh; hãy đối chiếu dependency thực tế trong lockfile và nâng cấp lên bản vá phù hợp hoặc mới hơn.

Không chỉ dựa vào allowlist để phòng SSRF. Hãy kết hợp phiên bản đã vá, host tin cậy, path giới hạn và network egress controls. Khi Backstage nâng cấp, kiểm tra release notes về cách xác thực redirect chain và thay đổi của URL reader.

## 11. Quy trình kiểm tra một URL trước khi cho phép

Trước khi thêm một host/path vào `backend.reading.allow`, hãy trả lời:

1. **Ai sở hữu host?** Có thuộc tổ chức hoặc nhà cung cấp đã được phê duyệt không?
2. **Backend cần đọc nội dung gì?** Chỉ một thư mục catalog, một schema hay toàn bộ host?
3. **Có integration reader không?** Nếu có, cấu hình integration và credential đúng cách trước khi mở generic allowlist.
4. **Có thể giới hạn path không?** Chỉ cho phép `/backstage/` hoặc `/openapi/` thay vì toàn bộ host nếu đủ dùng.
5. **Host có redirect không?** Kiểm tra open redirect và bảo đảm URL reader phiên bản đang chạy xác thực redirect theo allowlist.
6. **Backend có thể truy cập mạng nhạy cảm nào?** Đảm bảo network policy chặn metadata endpoint, localhost hoặc subnet nội bộ không cần thiết.
7. **Nội dung có nhạy cảm không?** Nếu backend đọc bằng credential riêng, người dùng kích hoạt thao tác có thể nhận dữ liệu vượt quyền trực tiếp của họ.
8. **Ai được thay đổi allowlist?** Giới hạn quyền sửa config, yêu cầu review và lưu audit trail.

Ví dụ kiểm tra thủ công với URL dự kiến:

| Câu hỏi | Ví dụ kết quả cần có |
| --- | --- |
| Host | `catalog.example.com` thuộc platform team |
| Path | `/backstage/` chỉ chứa catalog descriptor đã review |
| Reader | Generic reader hoặc integration reader đã xác định rõ |
| Authentication | Credential backend chỉ có quyền đọc nguồn này |
| Redirect | Không có redirect tới host/path không được duyệt |
| Network | Egress policy chặn metadata và management endpoints |
| Owner/review | Platform team chịu trách nhiệm và có reviewer |

Chỉ sau khi các điều kiện này được làm rõ mới đưa host/path vào cấu hình triển khai.

## 12. Bài thực hành

Thực hành trên môi trường development hoặc staging được phép, không sử dụng endpoint metadata hay tài nguyên production nhạy cảm:

1. Tạo một host thử nghiệm `catalog.example.com` và đặt một descriptor dưới `/backstage/`.
2. Cấu hình `backend.reading.allow` với host cụ thể và path `/backstage/`.
3. Khai báo một static `catalog.locations` trỏ tới file descriptor đó; khởi động backend và xác nhận entity được ingest.
4. Thử đọc một path khác trên cùng host, chẳng hạn `/private/secret.yaml`, và xác nhận URL reader từ chối theo allowlist.
5. Thử một host khác chưa được allow và xác nhận bị từ chối.
6. Nếu có GitHub integration, đăng ký một nguồn GitHub private bằng token thử nghiệm chỉ đọc; kiểm tra backend đọc được nguồn qua integration reader.
7. Thử descriptor có placeholder `$text` tới một URL ngoài allowlist để quan sát lỗi và xác định lớp URL reader gây ra lỗi.
8. Kiểm tra Catalog rules bằng một descriptor có kind ngoài allowlist; phân biệt lỗi đọc URL với lỗi policy kind.
9. Xem log và xác nhận không có token, header Authorization hoặc nội dung secret bị ghi ra.
10. Ghi lại phiên bản `@backstage/backend-defaults` được triển khai và đối chiếu advisory bảo mật liên quan.

Ma trận kết quả cần ghi nhận:

| Test case | Kết quả mong đợi | Ghi nhận |
| --- | --- | --- |
| Host/path được allow | URL reader đọc được nội dung | ... |
| Host được allow, path bị chặn | URL reader từ chối | ... |
| Host không được allow | URL reader từ chối | ... |
| Integration reader có credential hợp lệ | Đọc được nguồn thuộc integration | ... |
| Entity kind bị Catalog rules chặn | Nội dung đọc được nhưng entity không được ingest | ... |
| Credential không đủ quyền | Source control từ chối; log không lộ secret | ... |

## 13. Checklist và tiêu chí hoàn thành

Trước khi triển khai khả năng đọc URL của Backstage, hãy xác nhận:

- [ ] `backend.reading.allow` chỉ chứa host backend thực sự cần đọc.
- [ ] `paths` được dùng để thu hẹp URL khi host có nhiều loại nội dung.
- [ ] Wildcard chỉ dùng theo cú pháp được hỗ trợ và không bao phủ miền không liên quan.
- [ ] Nguồn Git đã có integration reader và credential backend phù hợp nếu cần.
- [ ] Generic URL reader chỉ được mở cho nguồn ngoài integration points đã cấu hình.
- [ ] File source được kiểm soát theo filesystem runtime và không trỏ tới secret.
- [ ] `catalog.rules` được cấu hình riêng để giới hạn kind entity; không nhầm với URL allowlist.
- [ ] Người dùng được cấp permission phù hợp cho các endpoint như `catalog.location.analyze`.
- [ ] Đã đánh giá rủi ro service-context của `UrlReaderService` và placeholder resolver.
- [ ] Host được allow không có open redirect nguy hiểm; redirect chain được kiểm soát bởi phiên bản đã vá.
- [ ] Network egress chặn instance metadata và endpoint nội bộ không cần thiết.
- [ ] Dependency Backstage đã được đối chiếu security advisory và cập nhật bản vá phù hợp.
- [ ] Có owner, review và audit cho mọi thay đổi allowlist.

Người học hoàn thành chủ đề **Nạp dữ liệu — Kiểm tra quyền đọc URL và nguồn nội dung được phép tải** khi có thể cấu hình host/path trong `backend.reading.allow`, phân biệt URL reader với Catalog rules và permission policy, kiểm tra nguồn Git/file/placeholder, và giải thích cách giảm rủi ro SSRF cùng việc backend đọc dữ liệu bằng quyền dịch vụ. Đây là nền tảng bảo mật cần có để **DEVOPS_BACKSTAGE** nạp Catalog metadata, API definitions và nội dung tích hợp từ những nguồn đáng tin cậy.

## Tài liệu tham khảo

- [Backstage — Descriptor Format: Substitutions in the Descriptor Format](https://github.com/backstage/backstage/blob/master/docs/features/software-catalog/descriptor-format.md#substitutions-in-the-descriptor-format)
- [Backstage — FetchUrlReader API](https://backstage.io/api/next/classes/_backstage_backend-defaults.packages_backend-defaults_src_entrypoints_urlReader.FetchUrlReader.html)
- [Backstage — Threat Model](https://backstage.io/docs/overview/threat-model/)
- [Backstage — Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/)
- [Backstage Security Advisory GHSA-q2x5-4xjx-c6p9](https://github.com/backstage/backstage/security/advisories/GHSA-q2x5-4xjx-c6p9)
