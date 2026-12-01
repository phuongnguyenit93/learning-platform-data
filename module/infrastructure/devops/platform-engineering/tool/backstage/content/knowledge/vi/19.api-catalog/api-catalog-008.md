# Kiểm tra đồng bộ giữa hợp đồng được công bố và nguồn phát hành

## 1. Mục tiêu và bối cảnh

API Catalog giúp các nhóm khám phá hợp đồng API, biết API do Component nào cung cấp, ai chịu trách nhiệm và những Component nào đang tiêu thụ nó. Tuy nhiên, một API entity xuất hiện trong Backstage chưa chứng minh hợp đồng đang được công bố khớp với file nguồn trong repository, artifact của release hoặc API thực tế đang chạy.

Một thay đổi có thể được merge vào `main`, nhưng pipeline release vẫn đóng gói một commit cũ. Catalog có thể tiếp tục đọc `openapi.yaml` từ branch khác. Deployment có thể đang chạy image mới trong khi endpoint tài liệu OpenAPI vẫn trả schema cũ. Nếu không có bước đối chiếu, người dùng có thể tích hợp theo một hợp đồng không khớp với phiên bản họ đang gọi.

Bài học thuộc chương **API Catalog** của module `DEVOPS_BACKSTAGE`. Nội dung tập trung vào quy trình kiểm tra tính đồng bộ giữa:

- **Hợp đồng nguồn (source contract):** OpenAPI, AsyncAPI, GraphQL schema hoặc Protobuf được quản lý trong version control.
- **Hợp đồng phát hành (release contract):** bản hợp đồng đã được kiểm tra, gắn với commit/tag và đóng gói cùng release artifact.
- **Hợp đồng công bố (Catalog contract):** nội dung `spec.definition` của API entity sau khi Software Catalog xử lý descriptor.
- **Hợp đồng runtime (deployed contract):** giao diện mà service đang triển khai thực sự cung cấp ở môi trường mục tiêu.

Sau bài học, bạn có thể:

1. Khai báo API entity và liên kết nó với Component cung cấp/tiêu thụ API.
2. Dùng `$text` để nạp hợp đồng từ file nguồn có cùng location với `catalog-info.yaml`.
3. Xác định nguồn chuẩn và version của hợp đồng theo từng release.
4. Thiết kế CI kiểm tra schema, breaking change, implementation contract và provenance.
5. Làm mới Catalog, đọc lại API entity và so sánh `spec.definition` với release artifact.
6. Đối chiếu hợp đồng công bố với endpoint tài liệu của service đang chạy.
7. Xử lý contract drift, stale Catalog, version mismatch và lỗi đồng bộ.

## 2. Mô hình API trong Software Catalog

### 2.1. API entity mô tả một hợp đồng

Backstage sử dụng entity `kind: API` để mô tả một interface mà Component có thể cung cấp. API entity có các trường chính:

- `metadata.name`: tên định danh của API.
- `spec.type`: định dạng hợp đồng như `openapi`, `asyncapi`, `graphql` hoặc `grpc`.
- `spec.lifecycle`: trạng thái vòng đời, ví dụ `experimental`, `production`, `deprecated`.
- `spec.owner`: User hoặc Group chịu trách nhiệm cuối cùng.
- `spec.system`: System chứa API, nếu có.
- `spec.definition`: nội dung hợp đồng tương ứng với `spec.type`.

Ví dụ API entity cho Payment API:

```yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payment-api
  description: Hợp đồng REST API xử lý thanh toán
  annotations:
    acme.example.com/release-ref: v2.4.0
    acme.example.com/source-commit: 8a6d9f2
    acme.example.com/contract-sha256: sha256:0123456789abcdef
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments-platform
  system: payment-platform
  definition:
    $text: ./openapi/openapi.yaml
```

Các annotation `acme.example.com/*` là quy ước metadata do tổ chức tự định nghĩa để truy vết release. Chúng không phải annotation chuẩn do Backstage tự tạo; pipeline cần cập nhật chúng theo release thực tế. Giá trị hash trong ví dụ chỉ là minh họa.

`spec.definition` là nội dung hợp đồng mà API Docs plugin đọc để hiển thị. Catalog lưu kết quả đã xử lý của descriptor; nó không tự kiểm tra rằng implementation đã triển khai đúng mọi operation trong file OpenAPI.

Owner của API entity có thể trùng hoặc khác owner của Component cung cấp. Nếu nhiều Component cùng triển khai/duy trì một hợp đồng, hãy chọn một Group chịu trách nhiệm cuối cùng cho API entity và ghi quan hệ provider riêng cho từng Component.

### 2.2. Liên kết API với Component cung cấp

Component khai báo API mà nó cung cấp bằng `spec.providesApis`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-service
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-platform
  system: payment-platform
  providesApis:
    - payment-api
```

Catalog tạo quan hệ `providesApi` từ Component tới API entity và quan hệ ngược `apiProvidedBy`. Người xem có thể lần từ hợp đồng về Component chịu trách nhiệm triển khai.

API entity cũng phải được ingest vào Catalog qua một location đã đăng ký. Khai báo `providesApis` chỉ tạo quan hệ tham chiếu; nó không tự tạo API entity còn thiếu. Có thể đặt nhiều descriptor trong cùng location hoặc đăng ký location riêng cho API descriptor, miễn là entity reference khớp.

### 2.3. Liên kết Component tiêu thụ API

Component consumer có thể khai báo API mà nó sử dụng:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: billing-web
spec:
  type: website
  lifecycle: production
  owner: group:default/billing-team
  system: billing-platform
  consumesApis:
    - payment-api
```

Catalog tạo quan hệ `consumesApi` và quan hệ ngược `apiConsumedBy`. Quan hệ này hỗ trợ khám phá tác động khi API thay đổi hoặc bị deprecated. Nó không tự chứng minh client thực sự gọi đúng endpoint hay tương thích với schema mới; điều đó cần kiểm thử contract/integration.

### 2.4. Entity reference và tên API

API entity có entity reference theo dạng:

```text
api:default/payment-api
```

Khi dùng reference trong cùng namespace `default`, có thể viết ngắn là `payment-api` trong các trường hỗ trợ entity reference. Trong script CI và API Catalog REST, nên dùng full reference để tránh nhầm entity cùng tên ở namespace khác.

## 3. Quản lý source contract và liên kết tới API entity

### 3.1. Đặt hợp đồng trong repository của service

Cấu trúc repository ví dụ:

```text
payment-service/
├── catalog-info.yaml
├── openapi/
│   └── openapi.yaml
├── src/
├── tests/
│   └── contract/
└── scripts/
    ├── check-breaking-changes.sh
    └── verify-catalog-contract.sh
```

Hợp đồng được review cùng code và có lịch sử Git. `catalog-info.yaml` khai báo API entity, còn file `openapi/openapi.yaml` giữ nội dung hợp đồng. Khi source code thay đổi, pull request có thể cập nhật hợp đồng trong cùng revision.

### 3.2. Nạp definition bằng $text

Descriptor format của Software Catalog hỗ trợ `$text`, `$json` và `$yaml` để nạp nội dung file tham chiếu vào entity. Với hợp đồng OpenAPI, `$text` phù hợp vì `spec.definition` cần là một chuỗi:

```yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payment-api
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments-platform
  definition:
    $text: ./openapi/openapi.yaml
```

Đường dẫn tương đối được phân giải từ thư mục chứa `catalog-info.yaml`, không phải từ working directory của tiến trình CI. Vì vậy, nếu descriptor nằm trong `services/payment/catalog-info.yaml`, đường dẫn phải được tính từ `services/payment/`.

`$text` có thể trỏ tới URL tuyệt đối nếu cần lấy hợp đồng từ một artifact server. Với host không thuộc các integration/read target đã cấu hình, backend phải cho phép host và path đó trong `backend.reading.allow`. Chỉ allow host/path cần thiết; không mở rộng danh sách đọc một cách tùy tiện.

### 3.3. Cùng repository hay nguồn hợp đồng bên ngoài?

| Cách tổ chức | Phù hợp khi | Điểm cần kiểm soát |
| --- | --- | --- |
| `./openapi/openapi.yaml` cùng repository | Service sở hữu và phát hành API | Descriptor và file contract phải cùng revision |
| URL tới artifact server | Hợp đồng được đóng gói trong release registry | URL nên trỏ tới artifact bất biến; backend cần allow host/path |
| Repository hợp đồng dùng chung | Nhiều service cùng quản lý schema hoặc API gateway | Quyền review, version và pipeline đồng bộ giữa repository |
| API definition sinh từ code | Framework tạo schema từ annotation/model | CI phải build đúng source revision và kiểm tra output không trôi |

Không nên lấy hợp đồng từ URL `latest` không cố định nếu cần chứng minh một release cụ thể. URL đó có thể thay đổi nội dung sau khi task đã chạy, khiến kết quả không thể tái lập.

### 3.4. Phân biệt các annotation nguồn

- `backstage.io/managed-by-location` được Catalog tự thêm để chỉ location đã quản lý entity; thông thường không viết tay annotation này.
- `backstage.io/managed-by-origin-location` ghi location gốc đã dẫn tới entity trong trường hợp location ủy quyền.
- `backstage.io/source-location` chỉ nơi chứa source code của entity trong những mô hình mà Catalog descriptor không được ingest trực tiếp từ repository source.
- Annotation tùy chỉnh như `acme.example.com/release-ref` hoặc `acme.example.com/contract-sha256` là metadata truy vết do tổ chức định nghĩa.

Các annotation này không thay thế `spec.definition`. Khi kiểm tra đồng bộ, hãy đọc nội dung `spec.definition` đã được Catalog xử lý và đối chiếu với artifact nguồn.

## 4. Xác định nguồn chuẩn và version của hợp đồng

### 4.1. Phân biệt source, release và runtime

Một quy trình kiểm tra đáng tin cậy phải xác định rõ mỗi bản hợp đồng đại diện cho điều gì:

| Bản hợp đồng | Nguồn | Ý nghĩa |
| --- | --- | --- |
| Source contract | File trong Git ở commit đang review | Thay đổi được đề xuất |
| Release contract | File đã được lint/test và đóng gói cùng release tag/artifact | Hợp đồng được phê duyệt cho release |
| Catalog contract | `spec.definition` trong API entity sau khi Catalog xử lý descriptor | Hợp đồng Backstage đang công bố |
| Runtime contract | Schema lấy từ service/gateway đang triển khai | Giao diện môi trường thực tế đang phục vụ |

Luồng mong đợi:

```mermaid
flowchart LR
    A["Source contract trong Git"] --> B["CI: lint, diff, contract test"]
    B --> C["Release artifact + commit + hash"]
    C --> D["Catalog API entity"]
    C --> E["Deployment"]
    D --> F["Đọc lại spec.definition"]
    E --> G["Đọc runtime contract"]
    F --> H{"Catalog = release?"}
    G --> I{"Runtime = release?"}
    H -->|Có| J["Catalog đồng bộ"]
    H -->|Không| K["Catalog drift"]
    I -->|Có| L["Runtime đồng bộ"]
    I -->|Không| M["Runtime drift"]
```

Git là nguồn quản lý thay đổi; release artifact là snapshot được phê duyệt; Catalog là bản công bố; runtime là bằng chứng triển khai. Không nên dùng một trong ba bản sau để thay thế kiểm tra hai bản còn lại.

### 4.2. Gắn version hợp đồng với release

OpenAPI `info.version` là version của API contract theo quy ước của nhóm. Git tag là version của source/release. Hai giá trị có thể trùng nhau nếu tổ chức quy định như vậy, nhưng không tự động đồng nghĩa.

Ví dụ:

```yaml
openapi: 3.0.3
info:
  title: Payment API
  version: 2.4.0
servers:
  - url: https://api.example.com/payments/v2
```

Release có thể được gắn tag `payment-service-v2.4.0` và lưu commit SHA. Hãy quy định rõ mapping giữa:

- Git tag hoặc release ID.
- `info.version` trong hợp đồng.
- Version của image/package được triển khai.
- Hash của file hợp đồng.
- Entity reference trong Catalog.

Không suy ra version contract từ `metadata.name` của API entity; tên entity thường là định danh ổn định qua nhiều release.

### 4.3. Công bố current contract và historical contract

Một API entity thông thường phản ánh bản definition hiện được Catalog ingest/publish cho entity đó. Catalog không tự tạo một lịch sử phiên bản hợp đồng để người tiêu thụ chọn từng release.

Có hai chiến lược thường dùng:

1. **Một entity đại diện hợp đồng hiện tại:** cập nhật definition khi release mới được phê duyệt. Lưu tag, commit và hash để truy vết bản đang công bố.
2. **Entity riêng cho major version:** ví dụ `payment-api-v1` và `payment-api-v2`, mỗi entity có definition, lifecycle và migration/deprecation policy riêng.

Nếu cần giữ hợp đồng của mọi release cũ, lưu artifact bất biến trong release registry hoặc version control. Không dựa vào lần refresh tiếp theo của một entity Catalog để giữ lại nội dung cũ.

### 4.4. Định danh chính xác release artifact

Một release record nên lưu ít nhất:

- Entity ref: `api:default/payment-api`.
- Git repository và commit SHA.
- Git tag/release ID.
- Contract file path.
- Raw SHA-256 của file.
- Semantic hash sau khi parse/normalize, nếu nhóm có chuẩn hóa.
- Image/package digest được deploy.
- Thời gian phát hành và môi trường triển khai.

Raw hash giúp chứng minh file byte-for-byte giống nhau. Semantic hash có thể bỏ qua khác biệt whitespace hoặc thứ tự key của YAML/JSON, nhưng thuật toán canonicalization phải được version hóa và giữ nguyên thứ tự các array có ý nghĩa.

## 5. Kiểm tra hợp đồng trước khi phát hành

### 5.1. Validate cấu trúc và lint

Trước khi merge hoặc tạo release, CI nên kiểm tra:

1. YAML/JSON parse được.
2. Hợp đồng đúng version OpenAPI/AsyncAPI mà toolchain hỗ trợ.
3. Required field, schema reference và operation ID hợp lệ.
4. `$ref` nội bộ/ngoài file resolve được.
5. Naming, tags, security scheme, error response và server URL tuân theo quy ước.
6. Không có secret, token hoặc thông tin môi trường nhạy cảm trong contract.

Có thể dùng Spectral hoặc Redocly CLI để lint OpenAPI. Hãy pin phiên bản rule set và tool trong repository để kết quả CI có thể tái lập.

### 5.2. Phát hiện breaking change

So sánh hợp đồng mới với hợp đồng của release gần nhất:

- Xóa path hoặc operation đang được sử dụng.
- Xóa/đổi tên parameter hoặc thay đổi vị trí `path`, `query`, `header`.
- Thay đổi request field từ optional thành required.
- Thu hẹp kiểu dữ liệu hoặc tập giá trị được chấp nhận.
- Xóa response code hoặc response field mà consumer phụ thuộc.
- Thay đổi security requirement theo hướng yêu cầu thêm quyền.
- Thay đổi semantics của field mà không thể phát hiện chỉ bằng diff schema.

Tool như `oasdiff` có thể phát hiện nhiều thay đổi cấu trúc trong OpenAPI. Kết quả tool cần được review theo policy versioning của tổ chức; không phải mọi diff đều có cùng mức ảnh hưởng.

Nếu có breaking change, pipeline cần yêu cầu major version mới, migration window, compatibility endpoint hoặc approval ngoại lệ có người chịu trách nhiệm. Không âm thầm publish một hợp đồng không tương thích dưới cùng version.

### 5.3. Kiểm tra implementation có tuân thủ contract

Schema hợp lệ chưa chứng minh service thực thi đúng schema. Cần thêm một hoặc nhiều lớp kiểm tra:

- Unit/integration tests cho các operation quan trọng.
- OpenAPI-driven tests hoặc property-based tests chống lại service đang chạy trong môi trường test.
- Consumer-driven contract tests nếu provider và consumer quản lý contract riêng.
- Kiểm tra response status, headers, content type, required fields và error payload.
- Kiểm tra authentication/authorization và behavior khi request không hợp lệ.

Các công cụ như Schemathesis có thể tạo test từ OpenAPI; Pact phù hợp với mô hình consumer-driven contract. Chọn công cụ theo giao thức và cách nhóm quản lý contract.

### 5.4. Kiểm tra server URL và environment

OpenAPI `servers` mô tả base URL của API. Hãy xác định liệu API Catalog công bố:

- Base URL production ổn định.
- Server variables để người dùng chọn environment.
- Hay một URL trung lập, kèm hướng dẫn môi trường riêng.

Không để hợp đồng production vô tình trỏ tới localhost, staging hoặc một endpoint nội bộ chỉ có thể truy cập từ CI. Nếu definition không có `servers`, một số API viewer có thể fallback sang base URL của Backstage, gây hiểu nhầm khi thử request.

### 5.5. Gắn hợp đồng với artifact được phát hành

Khi release:

1. Checkout đúng commit/tag.
2. Lấy contract từ đúng source revision.
3. Chạy lint, breaking diff và implementation contract tests.
4. Tạo package/artifact có chứa contract hoặc lưu contract bất biến cạnh release.
5. Tính hash và lưu commit SHA, release ID, image digest.
6. Chỉ đánh dấu release hợp lệ khi tất cả check bắt buộc đạt.

Nếu code sinh OpenAPI từ annotation hoặc framework, hãy build bằng cùng commit và cấu hình release. Không lấy file generate từ một workspace cũ hoặc artifact không có provenance.

## 6. Đồng bộ và xác minh API entity trong Catalog

### 6.1. Catalog là bản công bố đã qua xử lý

Software Catalog ingest descriptor từ một location, chạy processors và stitching, rồi trả entity đã được xử lý qua REST API. Vì vậy, khi kiểm tra đồng bộ, hãy đọc entity từ Catalog API thay vì chỉ đọc lại file YAML trong repository.

Một API entity có thể chưa cập nhật ngay sau khi commit mới được merge. Nguyên nhân thường gặp:

- Location chưa được refresh hoặc chưa tới chu kỳ refresh.
- `catalog-info.yaml` đang được quản lý từ branch/tag khác với branch vừa phát hành.
- `$text` trỏ sai đường dẫn tương đối hoặc sai URL.
- Backend không đọc được file tham chiếu do SCM integration hoặc `backend.reading.allow`.
- Entity có lỗi processing hoặc source location không còn tồn tại.

### 6.2. Làm mới entity

Catalog REST API có endpoint refresh entity. Ví dụ gửi yêu cầu refresh cho API entity:

```bash
curl --fail-with-body -X POST "$BACKSTAGE_BASE_URL/api/catalog/refresh" \
  -H "Authorization: Bearer $BACKSTAGE_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"entityRef":"api:default/payment-api"}'
```

`BACKSTAGE_BASE_URL` là backend base URL của môi trường, chưa bao gồm `/api/catalog`. Endpoint có thể cần Backstage identity token và quyền phù hợp theo permission policy của tổ chức.

Refresh là yêu cầu để Catalog xử lý lại entity từ source location. Không coi response của lệnh refresh là bằng chứng rằng nội dung mới đã được ingest xong; cần đọc lại entity và so sánh nội dung.

### 6.3. Đọc API entity đã được Catalog xử lý

Đọc entity theo kind, namespace và name:

```bash
curl --fail-with-body \
  "$BACKSTAGE_BASE_URL/api/catalog/entities/by-name/api/default/payment-api" \
  -H "Authorization: Bearer $BACKSTAGE_TOKEN"
```

Catalog API trả entity cuối cùng sau processing/stitching, không phải descriptor YAML nguyên bản. Vì vậy, trường `spec.definition` trong response là nội dung hợp đồng mà API Catalog đang công bố.

Trong script CI, có thể trích xuất definition:

```bash
curl --fail-with-body \
  "$BACKSTAGE_BASE_URL/api/catalog/entities/by-name/api/default/payment-api" \
  -H "Authorization: Bearer $BACKSTAGE_TOKEN" \
  | jq -er '.spec.definition' > catalog-openapi.yaml
```

Hãy kiểm tra HTTP status, entity reference, `spec.type`, `spec.lifecycle`, `spec.owner` và `spec.definition`. Nếu API entity trả 404, definition rỗng hoặc processing error, pipeline không được đánh dấu đồng bộ.

### 6.4. So sánh definition và release artifact

Sau khi đọc lại entity, so sánh `catalog-openapi.yaml` với hợp đồng trong release artifact:

```bash
./scripts/compare-contracts.sh \
  release/openapi.yaml \
  catalog-openapi.yaml
```

`compare-contracts.sh` là script của repository, cần thực hiện:

1. Parse hai file bằng parser hỗ trợ đúng định dạng.
2. Kiểm tra cả hai có cùng API type và version theo policy.
3. Chuẩn hóa YAML/JSON theo thuật toán đã version hóa.
4. So sánh semantic hash hoặc cấu trúc đã chuẩn hóa.
5. Báo rõ field/path khác nhau nếu có drift.

Nếu policy yêu cầu byte-for-byte identity, có thể so sánh raw SHA-256. Nếu Catalog hoặc quá trình build chuẩn hóa định dạng, semantic comparison thường hữu ích hơn. Dù chọn cách nào, pipeline phải dùng cùng một quy tắc ở mọi release.

Ngoài definition, hãy so sánh metadata truy vết:

```bash
jq -r '.metadata.annotations["acme.example.com/release-ref"]' catalog-entity.json
jq -r '.metadata.annotations["acme.example.com/source-commit"]' catalog-entity.json
jq -r '.metadata.annotations["acme.example.com/contract-sha256"]' catalog-entity.json
```

Các annotation này chỉ có giá trị khi pipeline cập nhật chúng từ release record đáng tin cậy. Metadata trùng nhưng `spec.definition` khác vẫn là contract drift; hash trùng nhưng tag/commit sai vẫn là provenance mismatch.

### 6.5. Chờ Catalog cập nhật có giới hạn

Catalog refresh và processing có thể bất đồng bộ. Pipeline nên poll với deadline thay vì đọc đúng một lần rồi kết luận:

```bash
for attempt in $(seq 1 20); do
  if curl --fail-with-body \
      "$BACKSTAGE_BASE_URL/api/catalog/entities/by-name/api/default/payment-api" \
      -H "Authorization: Bearer $BACKSTAGE_TOKEN" \
      -o catalog-entity.json; then
    if jq -er '.spec.definition' catalog-entity.json > catalog-openapi.yaml; then
      if ./scripts/compare-contracts.sh release/openapi.yaml catalog-openapi.yaml; then
        echo "Catalog contract matches release artifact"
        exit 0
      fi
    fi
  fi

  sleep 3
done

echo "Catalog contract did not converge to the release contract"
exit 1
```

Đây là ví dụ shell rút gọn. Trong production, phân biệt lỗi tạm thời (entity chưa refresh xong, 404 ngắn hạn, 5xx) với mismatch đã ổn định. Nên log entity ref, expected release, commit và hash để điều tra.

## 7. Đối chiếu với API đang triển khai

### 7.1. Vì sao phải kiểm tra runtime riêng?

Catalog entity chỉ cho biết hợp đồng đang được công bố. Nó không truy vấn service để xác nhận deployment hiện tại có thực thi đúng hợp đồng đó hay không.

Một số tình huống thường gặp:

- Catalog đã công bố OpenAPI 2.4.0 nhưng production vẫn chạy image 2.3.1.
- Image mới đã deploy nhưng gateway vẫn route tới backend cũ.
- API server phục vụ `openapi.json` từ một package khác với package đang chạy.
- Release contract đúng nhưng cấu hình environment làm thay đổi route, auth hoặc response behavior.

Vì vậy, kiểm tra runtime cần chạy sau deploy vào môi trường mục tiêu, tối thiểu ở staging và theo mức rủi ro của service ở production.

### 7.2. Lấy contract từ endpoint runtime

Nếu service công bố schema tại endpoint như `/openapi.json` hoặc `/openapi.yaml`, CI có thể lấy về:

```bash
curl --fail-with-body \
  "$PAYMENT_API_BASE_URL/openapi.json" \
  -H "Authorization: Bearer $READ_ONLY_API_TOKEN" \
  -o runtime-openapi.json

./scripts/compare-contracts.sh \
  release/openapi.yaml \
  runtime-openapi.json
```

URL và cơ chế xác thực phụ thuộc service. Dùng credential chỉ có quyền đọc schema hoặc kiểm thử; không đưa token có quyền ghi dữ liệu production vào job verification.

### 7.3. Chuẩn hóa trước khi so sánh

Hợp đồng runtime có thể khác source contract ở những phần được sinh theo môi trường:

- `servers` chứa hostname production/staging.
- Server variables để người dùng chọn environment.
- URL callback hoặc OAuth issuer thay đổi theo environment.
- Metadata build timestamp hoặc generator version.
- Thứ tự key, format YAML/JSON hoặc whitespace.

Hãy xác định rõ field nào được phép khác. Có thể loại bỏ các trường environment-specific trong bước canonicalization, nhưng không được loại bỏ path, method, schema, required field, security requirement hoặc response contract cần kiểm chứng.

Nếu runtime schema không thể được lấy trực tiếp, có thể xác minh qua:

- Version/build endpoint do service công bố.
- Image digest và deployment metadata.
- Integration tests chạy vào endpoint của môi trường.
- OpenAPI-driven contract tests và consumer tests.

Các bằng chứng này bổ sung cho nhau. Version endpoint trùng không tự chứng minh schema không drift; test một số operation cũng không chứng minh mọi operation đều đúng.

### 7.4. Kiểm tra deployment đang chạy đúng release

Ngoài contract, nên đối chiếu release provenance:

| Thành phần | Giá trị cần đối chiếu |
| --- | --- |
| Release artifact | Release tag, commit SHA, contract hash |
| Container/package | Immutable digest, build ID, source commit |
| Deployment | Image digest thực tế, rollout revision, environment |
| Runtime contract | Version và semantic hash lấy từ endpoint |
| Catalog entity | `spec.definition`, release annotation và owner |

Nếu image digest không khớp release record, dừng xác nhận dù runtime contract có vẻ giống nhau. Có thể có hai build khác nhau cùng sinh ra một schema nhưng chứa logic hoặc dependency khác.

## 8. Pipeline kiểm tra đồng bộ end-to-end

### 8.1. Các cổng chất lượng

Một release pipeline có thể dùng các cổng sau:

1. **Source gate:** lint và validate contract trong pull request.
2. **Compatibility gate:** so sánh với release trước và đánh giá breaking change.
3. **Implementation gate:** chạy contract/integration tests với service build từ commit hiện tại.
4. **Artifact gate:** đóng gói contract, commit SHA, release tag, image digest và hash.
5. **Catalog gate:** refresh API entity, đọc `spec.definition` và so sánh với release artifact.
6. **Deployment gate:** triển khai đúng artifact và xác nhận runtime contract/version.
7. **Post-release audit:** lưu kết quả kiểm tra cùng release record.

### 8.2. GitHub Actions mẫu cho source contract

Ví dụ rút gọn cho pull request và release tag:

```yaml
name: Verify API contract

on:
  pull_request:
    paths:
      - 'openapi/**'
      - 'catalog-info.yaml'
      - 'src/**'
      - 'tests/contract/**'
      - '.github/workflows/api-contract.yml'
  push:
    tags:
      - 'payment-service-v*'

jobs:
  contract:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0

      - uses: actions/setup-node@v4
        with:
          node-version: 22

      - name: Install contract tooling
        run: npm ci

      - name: Lint OpenAPI
        run: npx @redocly/cli lint openapi/openapi.yaml

      - name: Check compatibility
        run: ./scripts/check-breaking-changes.sh openapi/openapi.yaml

      - name: Test implementation against contract
        run: npm run test:contract

      - name: Record provenance
        run: |
          git rev-parse HEAD > release-commit.txt
          sha256sum openapi/openapi.yaml > contract-sha256.txt
```

Script `check-breaking-changes.sh` cần lấy đúng baseline là hợp đồng của release gần nhất được phê duyệt; không so sánh tùy tiện với branch hiện tại hoặc file chưa phát hành. `test:contract` là script của service, có thể chạy Schemathesis, integration tests hoặc consumer contract tests theo kiến trúc thực tế.

### 8.3. Job đồng bộ và đọc lại Catalog

Sau khi release artifact đã được tạo và source location của API entity trỏ đúng revision dự kiến, pipeline có thể:

1. Yêu cầu Catalog refresh entity.
2. Poll Catalog REST API.
3. Lấy `spec.definition` đã được xử lý.
4. So sánh definition với contract trong release artifact.
5. Kiểm tra release-ref, source-commit và contract hash nếu tổ chức có quy ước metadata.
6. Đánh dấu release gate thành công chỉ khi các phép kiểm tra đều đạt.

Ví dụ lệnh refresh và readback được trình bày ở mục 6. Không dùng response của `POST /refresh` làm kết quả cuối; kết quả cuối là phép so sánh trên entity đọc lại.

### 8.4. Đảm bảo Catalog đang đọc đúng release

Nếu `catalog-info.yaml` được Catalog quản lý từ URL trỏ tới branch `main`, `$text: ./openapi/openapi.yaml` sẽ theo source location đó. Điều này phù hợp khi API entity đại diện **hợp đồng hiện tại của nhánh chính**.

Nếu API entity cần đại diện **hợp đồng của release bất biến**, phải đảm bảo source location hoặc URL trong `$text` trỏ tới tag/artifact tương ứng. Có thể:

- Đăng ký descriptor từ một tag bất biến.
- Dùng URL tới release artifact bất biến trong `spec.definition`.
- Dùng một quy trình phát hành cập nhật descriptor để trỏ tới artifact đã ký/đã lưu.

Với URL ngoài các integration được cấu hình, kiểm tra `backend.reading.allow`. Không gắn nhãn release v2.4.0 trong annotation trong khi `$text` vẫn đọc file từ branch `main` có thể đã chứa contract v2.5.0.

### 8.5. Phân biệt publish contract và deploy service

Một số tổ chức publish API entity trước deployment để consumer chuẩn bị migration; nơi khác chỉ publish sau khi deployment hoàn tất. Cả hai đều có thể hợp lệ nếu trạng thái được biểu diễn rõ.

Hãy định nghĩa:

- Khi nào API entity được cập nhật.
- Khi nào release được đánh dấu available.
- Khi nào consumer được phép chuyển sang version mới.
- Cách rollback Catalog contract nếu deployment rollback.
- Cách giữ lại API version cũ trong giai đoạn migration.

Không cập nhật `spec.lifecycle` thành `production` chỉ vì file đã merge; lifecycle phản ánh trạng thái vòng đời API theo policy của tổ chức, còn trạng thái deploy cần được xác nhận riêng.

## 9. Xử lý contract drift và mismatch

### 9.1. Phân loại lệch đồng bộ

Không phải mọi mismatch đều có cùng nguyên nhân. Hãy xác định cặp nguồn đang khác nhau:

| Phát hiện | Ý nghĩa có thể có | Hành động ưu tiên |
| --- | --- | --- |
| Source khác release artifact | Artifact build từ commit cũ hoặc contract chưa được đóng gói | Kiểm tra commit/tag, rebuild artifact từ source đã phê duyệt |
| Release khác Catalog | Catalog đang đọc branch/tag khác, chưa refresh hoặc `$text` sai | Kiểm tra managed-by-location, source location, `$text`, processing status và refresh lại |
| Catalog đúng release nhưng runtime khác | Deployment cũ, gateway route sai hoặc runtime schema được sinh từ source khác | Kiểm tra image digest, rollout revision, gateway và endpoint schema |
| Runtime đúng release nhưng Catalog cũ | Catalog publish chưa hoàn tất hoặc metadata descriptor stale | Refresh entity, kiểm tra URL/tag và readback definition |
| Hash trùng nhưng version/commit khác | Có thể hai revision tạo cùng schema, nhưng provenance không trùng | Kiểm tra source commit, image digest và release record |
| Version trùng nhưng definition khác | Version không được quản lý nhất quán hoặc release bị ghi đè | Chặn promotion, tạo release record mới và sửa versioning policy |

### 9.2. Catalog stale

Khi Catalog vẫn hiển thị contract cũ:

1. Đọc `backstage.io/managed-by-location` để xác định location thực tế đang quản lý entity.
2. Kiểm tra location trỏ tới repository, branch/tag và descriptor đúng chưa.
3. Kiểm tra `$text` được phân giải từ đúng thư mục và file tồn tại.
4. Kiểm tra SCM integration, `backend.reading.allow` và processing errors.
5. Gửi refresh request và poll Catalog API.
6. So sánh lại `spec.definition` với release artifact.

Không xóa API entity rồi đăng ký lại chỉ để ép refresh. Entity có thể được một location đang hoạt động quản lý và sẽ được ingest lại; trước hết hãy sửa source location hoặc reference bị sai.

### 9.3. Runtime contract không khớp

Nếu runtime schema khác release contract:

- Kiểm tra image/package digest thực tế và rollout revision.
- Kiểm tra gateway route, API gateway cache và service discovery.
- Kiểm tra endpoint schema có được sinh từ đúng build hay đang phục vụ file tĩnh cũ.
- Kiểm tra cấu hình feature flag hoặc versioned route làm thay đổi contract.
- Nếu mismatch ảnh hưởng consumer, kích hoạt quy trình incident/change management của tổ chức.

Không cập nhật Catalog để khớp với runtime drift một cách tự động. Trước tiên xác định runtime có đang chạy đúng release được phê duyệt hay không; nếu không, cần sửa deployment hoặc phát hành contract mới có review.

### 9.4. Breaking change được phát hiện sau khi publish

Nếu hợp đồng mới đã công bố nhưng phát hiện breaking change:

1. Đánh giá consumer bị ảnh hưởng qua quan hệ `apiConsumedBy`.
2. Dừng promotion hoặc rollback release nếu policy yêu cầu.
3. Khôi phục API entity về contract đã được phê duyệt gần nhất hoặc đánh dấu version mới là deprecated/experimental theo quyết định của owner.
4. Công bố migration guide và thời hạn tương thích.
5. Chạy lại contract tests với consumer đại diện.
6. Lưu incident/change record và nguyên nhân gốc.

Catalog relation giúp tìm consumer đã khai báo, nhưng không chắc chắn bao phủ mọi client bên ngoài Backstage. Kết hợp telemetry/API gateway logs và danh sách consumer từ hệ thống khác khi đánh giá tác động.

## 10. Bảo mật và provenance

Hợp đồng API có thể chứa thông tin về endpoint, auth scheme, internal path hoặc data model. Khi đưa hợp đồng vào Catalog và CI:

- Không đưa token, password, private key hoặc secret thật vào OpenAPI examples.
- Không công bố server URL nội bộ ra Catalog nếu người dùng không có quyền truy cập.
- Giới hạn `backend.reading.allow` vào host/path cần thiết khi dùng `$text` URL ngoài integration thông thường.
- Dùng Backstage identity token có quyền tối thiểu để gọi Catalog refresh/read API.
- Dùng credential read-only để lấy runtime schema và chạy contract tests.
- Không ghi bearer token hoặc response chứa dữ liệu nhạy cảm vào CI log.
- Giới hạn quyền publish/update API entity cho pipeline và nhóm owner được phê duyệt.
- Lưu release artifact và provenance ở nơi có retention, access control và audit phù hợp.

Custom annotations phải dùng namespace/domain do tổ chức sở hữu. Không dùng annotation tùy chỉnh để ghi secret hoặc dữ liệu cá nhân. `spec.owner` giúp tìm nhóm chịu trách nhiệm; nó không tự động trở thành access-control list cho API runtime hoặc Catalog REST API.

Với môi trường yêu cầu supply-chain assurance, ký release artifact hoặc tạo provenance/attestation gắn source commit, build workflow và image digest. Pipeline xác minh nên đọc attestation từ nguồn tin cậy thay vì tin metadata do một job không được bảo vệ tự ghi.

## 11. Ma trận kiểm thử

### 11.1. Kiểm thử source và release

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| OpenAPI YAML không parse được | CI fail ở source gate |
| `$ref` không resolve | CI fail trước release |
| Có breaking change không được phê duyệt | Compatibility gate fail |
| Hợp đồng đổi nhưng `info.version` không đổi theo policy | CI yêu cầu sửa version hoặc approval |
| Artifact được build từ commit khác với release tag | Provenance gate fail |
| Hash artifact không khớp release record | Release gate fail |

### 11.2. Kiểm thử Catalog

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| API entity chưa được đăng ký | Readback 404; không đánh dấu sync |
| `$text` trỏ sai file | Catalog processing error hoặc definition thiếu; gate fail |
| Catalog chưa refresh | Poll tiếp trong deadline |
| Catalog definition khớp artifact | Catalog gate pass |
| Catalog hash trùng nhưng definition khác | Gate fail và báo contract drift |
| Catalog release-ref/commit không khớp | Provenance mismatch; gate fail |
| API entity có `spec.type` không đúng | Gate fail |

### 11.3. Kiểm thử runtime

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Runtime OpenAPI khớp release contract | Runtime gate pass |
| Runtime có path/response schema khác | Runtime gate fail |
| Runtime endpoint timeout hoặc 5xx | Verification chưa kết luận; retry có giới hạn |
| Image digest không khớp release | Deployment gate fail dù schema có vẻ giống |
| Runtime schema thiếu server/environment fields được phép khác | Canonicalizer loại đúng field đã quy định; không bỏ qua contract fields |
| Không có runtime schema endpoint | Chạy integration/contract tests và xác minh deployment provenance |

## 12. Troubleshooting

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| API entity không xuất hiện | Descriptor chưa được đăng ký hoặc YAML không hợp lệ | Kiểm tra location và catalog processing status |
| API Docs hiển thị definition cũ | Catalog chưa refresh hoặc `$text` trỏ branch cũ | Kiểm tra managed-by-location, source ref và gửi refresh |
| `spec.definition` rỗng | `$text` không đọc được file hoặc field definition thiếu | Kiểm tra relative path, SCM integration và `backend.reading.allow` |
| Catalog đọc file khác với CI | Descriptor và CI dùng khác working directory/revision | Tính relative path từ `catalog-info.yaml` và pin commit/tag |
| API entity owner không đúng | Metadata descriptor stale | Cập nhật `spec.owner` và xác minh owner reference tồn tại |
| Component không hiện API cung cấp | Thiếu hoặc sai `spec.providesApis` | Kiểm tra entity reference và namespace |
| Consumer không hiện trong API entity | Consumer chưa khai báo `spec.consumesApis` | Cập nhật descriptor consumer |
| Breaking diff báo quá nhiều thay đổi | Baseline không phải release gần nhất hoặc tool/rules khác version | Pin tool và chọn baseline đã phát hành |
| Runtime schema khác Catalog | Deployment/gateway đang chạy release khác | So sánh image digest, commit và gateway routing |
| Refresh request bị 401/403 | Token sai hoặc thiếu permission | Dùng identity CI được cấp quyền refresh/read đúng phạm vi |
| Catalog API trả 404 trong lúc poll | Entity chưa được ingest hoặc refresh đang xử lý | Poll trong deadline rồi kiểm tra location/processing errors |
| Hash khác nhưng schema giống | Whitespace, ordering hoặc generator metadata thay đổi | Dùng semantic canonicalization đã version hóa |

## 13. Quy trình vận hành mẫu cho DEVOPS_BACKSTAGE

Giả sử `payment-service` cung cấp `payment-api`, còn `billing-web` tiêu thụ API đó:

1. Nhóm Payments cập nhật `openapi/openapi.yaml` cùng pull request thay đổi implementation.
2. CI lint schema, kiểm tra `$ref`, so sánh breaking change với release trước và chạy contract tests.
3. Reviewer API và owner phê duyệt thay đổi; `catalog-info.yaml` khai báo API entity bằng `$text` trỏ tới file nguồn.
4. Khi tạo release, pipeline đóng gói contract cùng commit SHA, release tag, image digest và hash.
5. Pipeline bảo đảm Catalog source location trỏ tới branch/tag hoặc artifact phù hợp với policy release.
6. Pipeline yêu cầu Catalog refresh, đọc `api:default/payment-api` và so sánh `spec.definition` với release artifact.
7. Sau deploy staging, pipeline lấy runtime OpenAPI hoặc chạy contract tests, rồi đối chiếu image digest.
8. Chỉ đánh dấu release gate thành công khi source, release artifact, Catalog và runtime đều khớp theo policy.
9. Nếu API thay đổi breaking, nhóm dùng quan hệ `apiConsumedBy` để thông báo consumer và duy trì migration window.

Với API có nhiều major version cùng tồn tại, tạo entity riêng cho từng major version hoặc một cơ chế versioning được tổ chức kiểm soát. Không ghi đè contract cũ trong Catalog nếu consumer vẫn cần tra cứu và tích hợp với phiên bản đó.

## 14. Bài tập thực hành

Một nhóm phát triển `inventory-service` cung cấp REST API cho `warehouse-web` và `stock-worker`. Hợp đồng OpenAPI nằm trong repository cùng `catalog-info.yaml`. Release `v3.2.0` đã được deploy lên staging, nhưng API Docs trong Backstage vẫn hiển thị `info.version: 3.1.0`.

Hãy thực hiện:

1. Viết API entity cho `inventory-api` với owner, system, type, lifecycle và `$text`.
2. Khai báo `providesApis` cho `inventory-service` và `consumesApis` cho hai consumer.
3. Đề xuất metadata truy vết release gồm tag, commit SHA, image digest và contract hash.
4. Thiết kế CI lint, breaking-change diff và contract tests.
5. Viết lệnh refresh và readback API entity từ Catalog REST API.
6. Mô tả cách so sánh `spec.definition` với release artifact.
7. Đề xuất cách xác minh runtime schema và image digest trên staging.
8. Liệt kê các nguyên nhân khiến Catalog vẫn hiển thị version 3.1.0.
9. Xây dựng hành động xử lý khi Catalog contract đúng nhưng runtime contract sai.

**Tiêu chí hoàn thành:** xác định được nguồn chuẩn; API entity trỏ đúng file/version; provider/consumer relations chính xác; CI kiểm tra schema và compatibility; Catalog readback khớp release artifact; runtime được xác nhận riêng; mismatch có quy trình xử lý và provenance rõ ràng.

## Tài liệu tham khảo chính thức

- [Backstage – Catalog Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage – Software Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/)
- [Backstage – Well-known Catalog Annotations](https://backstage.io/docs/features/software-catalog/well-known-annotations/)
- [Backstage – Software Catalog Overview](https://backstage.io/docs/features/software-catalog/)
- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html)
- [Redocly CLI](https://redocly.com/docs/cli/)
- [oasdiff](https://github.com/Tufin/oasdiff)
- [Schemathesis](https://schemathesis.readthedocs.io/)
- [Pact Documentation](https://docs.pact.io/)
