# Thiết kế golden path gồm template, pipeline, tài liệu và cấu hình quan sát

Một golden path tốt giúp lập trình viên tạo và vận hành dịch vụ theo một quy trình đã được nền tảng kiểm chứng. Người dùng chọn một mẫu phù hợp, điền thông tin cần thiết, nhận repository có cấu trúc chuẩn, chạy pipeline có các cổng chất lượng, đọc được hướng dẫn vận hành và có sẵn tín hiệu quan sát. Nhóm nền tảng duy trì đường đi này như một sản phẩm nội bộ, có phiên bản, có người sở hữu và có cơ chế tiếp nhận phản hồi.

Trong bài thực hành này, bạn sẽ thiết kế một golden path cho dịch vụ HTTP `orders-api`. Bài tập kết nối service catalog, template, CI/CD, tài liệu và observability thành một hành trình thống nhất. Các ví dụ dùng Backstage Catalog, GitHub Actions, Kubernetes và OpenTelemetry để minh họa. Nếu môi trường của bạn dùng công cụ khác, hãy giữ nguyên hợp đồng đầu vào, đầu ra và tiêu chí kiểm chứng rồi ánh xạ các bước sang công cụ tương ứng.

## Mục tiêu

Sau khi hoàn thành, bạn có thể:

- Mô tả hành trình từ lúc lập trình viên yêu cầu một dịch vụ đến khi dịch vụ có thể được triển khai và vận hành.
- Xác định đầu vào bắt buộc, giá trị mặc định, chính sách và đầu ra của golden path.
- Thiết kế template sinh repository có metadata catalog, mã nguồn khởi tạo, pipeline, tài liệu và cấu hình quan sát.
- Thiết lập pipeline với các cổng kiểm tra có thể giải thích và có bằng chứng.
- Chuẩn hóa README, hướng dẫn phát triển và runbook để người nhận dịch vụ tự xử lý công việc thường gặp.
- Cấu hình tín hiệu metrics, logs và traces theo OpenTelemetry; xác định dashboard, SLI và cảnh báo ban đầu.
- Kiểm chứng golden path từ góc nhìn developer, nhận diện điểm thất bại và đề xuất cách cải tiến.

## Bối cảnh và phạm vi bài tập

Một nhóm sản phẩm cần tạo dịch vụ `orders-api` để xử lý đơn hàng. Trước đây, mỗi nhóm tự tạo repository, tự chọn cấu trúc pipeline, tự viết tài liệu và tự cấu hình dashboard. Kết quả là các dịch vụ có cách đặt tên khác nhau, thiếu owner trong catalog, pipeline bỏ sót kiểm tra bảo mật và khi có sự cố thì không rõ xem dashboard hay runbook nào.

Nhóm Platform Engineering muốn cung cấp một golden path có thể tái sử dụng. Lập trình viên chỉ cần chọn loại dịch vụ, nhập tên, owner, system, runtime và mức phân loại dữ liệu. Nền tảng tạo repository với các cấu phần cần thiết, đăng ký dịch vụ vào catalog và chạy pipeline chuẩn. Môi trường triển khai của bài tập là sandbox hoặc namespace phát triển.

Golden path trong bài tập bao gồm năm phần liên kết:

1. **Template:** thu thập đầu vào, kiểm tra quy ước và tạo cấu trúc repository.
2. **Pipeline:** xác minh mã nguồn, metadata, kiểm thử, quét bảo mật và đóng gói artifact.
3. **Tài liệu:** giải thích cách chạy, cấu hình, triển khai, hỗ trợ và xử lý sự cố.
4. **Observability:** chuẩn hóa thuộc tính dịch vụ, xuất telemetry, cung cấp dashboard và cảnh báo.
5. **Service catalog:** ghi nhận owner, system, vòng đời, liên kết tài liệu và trạng thái dịch vụ.

Bài tập tập trung thiết kế và kiểm chứng luồng chuẩn. Không cần triển khai lên production. Nếu không có portal hoặc cluster thực tế, bạn vẫn có thể hoàn thành bằng cách tạo các tệp mẫu, chạy kiểm tra cục bộ và ghi lại bằng chứng giả lập có nêu rõ giới hạn.

## Điều kiện chuẩn bị

Bạn cần:

- Hiểu cơ bản về Git, repository, pipeline CI/CD và dịch vụ HTTP.
- Có quyền tạo repository thử nghiệm hoặc một thư mục làm việc riêng.
- Có quyền truy cập portal/scaffolder của IDP nếu muốn chạy luồng tạo dịch vụ thực tế.
- Có runner CI và registry phát triển nếu muốn kiểm chứng bước build/publish.
- Có namespace Kubernetes dùng riêng cho thử nghiệm nếu muốn kiểm tra triển khai.
- Có OpenTelemetry Collector và Prometheus hoặc một backend quan sát tương đương nếu muốn kiểm tra telemetry end-to-end.

Chuẩn bị một vùng thử nghiệm tên `idp-golden-path-lab`. Dùng owner mẫu `group:default/commerce` và system mẫu `system:default/commerce`; thay bằng entity đã tồn tại trong catalog của môi trường bạn. Chọn runtime mà nhóm nền tảng thực sự hỗ trợ. Các đoạn lệnh `scripts/validate-catalog.sh`, `scripts/test.sh` và `scripts/security-scan.sh` trong ví dụ là giao diện minh họa; bạn cần ánh xạ chúng sang lệnh có thật trong dự án.

**An toàn khi thực hành:** chỉ dùng tài khoản, repository, registry và namespace thử nghiệm. Không đưa token, mật khẩu, private key hoặc dữ liệu khách hàng vào template, repository hay log. Pipeline chỉ cần quyền đọc mã nguồn và quyền ghi vào tài nguyên phát triển được chỉ định. Không trỏ cấu hình triển khai tới production.

## Sản phẩm cần bàn giao

Tạo một thư mục hoặc repository mẫu với cấu trúc tối thiểu sau:

```text
orders-api/
├── catalog-info.yaml
├── README.md
├── docs/
│   ├── development.md
│   └── runbook.md
├── .github/
│   └── workflows/
│       └── ci.yml
├── deploy/
│   └── values-dev.yaml
├── observability/
│   ├── otel-collector.yaml
│   └── alerts.yaml
├── scripts/
│   ├── validate-catalog.sh
│   ├── test.sh
│   └── security-scan.sh
└── src/
    └── ...
```

Nếu công cụ của bạn dùng tên thư mục khác, hãy giữ nguyên ý nghĩa của từng thành phần và ghi lại ánh xạ. Bài thực hành được xem là hoàn thành khi repository mẫu có đủ các cấu phần, mỗi cấu phần liên kết được với các cấu phần còn lại và bạn có bằng chứng kiểm chứng theo checklist ở cuối bài.

## Hoạt động 1: Vẽ hành trình developer và xác định hợp đồng golden path

Trước khi viết template, hãy xác định ai dùng golden path, họ cần cung cấp điều gì và nền tảng phải tạo ra kết quả nào.

**Bước 1. Ghi lại hành trình hiện tại.** Mô tả ngắn cách một developer hiện đang tạo dịch vụ: xin repository, khai báo owner, tạo pipeline, xin quyền registry, chuẩn bị manifest triển khai, viết tài liệu và yêu cầu cấu hình dashboard. Với mỗi bước, ghi người hoặc nhóm chịu trách nhiệm, thời gian chờ và lỗi thường gặp. Nếu chưa có quy trình hiện tại, ghi đây là giả định để kiểm chứng với nhóm phát triển.

**Bước 2. Đặt mục tiêu cho hành trình chuẩn.** Ví dụ: developer có thể khởi tạo một dịch vụ thử nghiệm trong một lần điền biểu mẫu; repository được đăng ký catalog; pipeline chạy các kiểm tra tối thiểu; hướng dẫn chạy local và runbook được tạo sẵn; telemetry có service identity thống nhất. Mục tiêu phải quan sát được, tránh các câu chung chung như “dễ sử dụng” hoặc “tự động hóa nhiều hơn”.

**Bước 3. Xác định đầu vào.** Dùng bảng sau làm hợp đồng đầu vào ban đầu:

| Trường | Bắt buộc | Ví dụ | Quy tắc |
|---|---|---|---|
| `service_name` | Có | `orders-api` | Chữ thường, số và dấu gạch ngang; duy nhất trong phạm vi quy định |
| `owner` | Có | `group:default/commerce` | Phải trỏ tới team/group hợp lệ trong catalog |
| `system` | Có | `system:default/commerce` | Phải là system đã đăng ký |
| `runtime` | Có | `nodejs` | Chỉ chọn runtime có template và pipeline được hỗ trợ |
| `exposure` | Có | `internal` | Chọn `internal` hoặc loại đã được nền tảng phê duyệt |
| `data_classification` | Có | `internal` | Chọn theo chính sách phân loại dữ liệu của tổ chức |
| `criticality` | Có | `medium` | Dùng để gợi ý mức giám sát và yêu cầu vận hành |
| `description` | Có | `API xử lý đơn hàng` | Mô tả mục đích dịch vụ, không chứa bí mật |

Giá trị mặc định chỉ được dùng khi chúng an toàn và có ý nghĩa. Ví dụ, runtime có thể được chọn sẵn nếu template chỉ hỗ trợ một runtime; owner không nên tự động gán cho một nhóm không sở hữu dịch vụ. Với trường ảnh hưởng đến bảo mật hoặc quyền truy cập, yêu cầu developer xác nhận hoặc lấy từ nguồn tin cậy.

**Bước 4. Xác định đầu ra và chính sách.** Golden path phải tạo được repository, catalog descriptor, pipeline, tài liệu, cấu hình quan sát và hướng dẫn triển khai phát triển. Các chính sách tối thiểu gồm: tên hợp lệ; owner và system tồn tại; không ghi secret vào Git; dependency và image được kiểm tra; triển khai chỉ vào môi trường cho phép; telemetry không gắn nhãn bằng dữ liệu cá nhân hoặc giá trị có cardinality cao.

Ghi hợp đồng thành một tệp thiết kế, ví dụ `golden-path-contract.md`, với các mục: mục đích, người dùng, đầu vào, đầu ra, mặc định, chính sách, ngoại lệ và người sở hữu template. Đây là tài liệu giúp nhóm nền tảng và nhóm sản phẩm thống nhất kỳ vọng trước khi triển khai.

**Bằng chứng:** bảng đầu vào đã điền; sơ đồ hoặc mô tả hành trình; danh sách đầu ra và chính sách; tên người sở hữu golden path.

## Hoạt động 2: Thiết kế template và cấu trúc repository

Template là giao diện đầu tiên developer nhìn thấy. Một template tốt giúp họ hoàn thành công việc nhanh hơn, đồng thời tạo ra dịch vụ có cấu trúc phù hợp với cách nền tảng vận hành.

**Bước 1. Chọn một loại dịch vụ đủ hẹp.** Trong bài tập, template tạo một HTTP API chạy trong container và triển khai vào môi trường phát triển. Không gộp worker nền, frontend và database vào cùng template nếu chúng có vòng đời hoặc chính sách khác nhau. Khi có nhu cầu khác biệt, hãy tạo template chuyên biệt hoặc các lựa chọn có kiểm soát.

**Bước 2. Tạo cấu trúc repository.** Tạo các thư mục và tệp theo cấu trúc trong phần “Sản phẩm cần bàn giao”. Mỗi tệp phải có vai trò rõ ràng: `catalog-info.yaml` là metadata cho catalog; `ci.yml` là pipeline; `README.md` là trang bắt đầu; `docs/runbook.md` là hướng dẫn vận hành; `observability/` chứa cấu hình và quy ước telemetry.

**Bước 3. Khai báo metadata dịch vụ.** Với Backstage Catalog, một descriptor minh họa có thể như sau:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  description: API xử lý đơn hàng
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: experimental
  owner: group:default/commerce
  system: system:default/commerce
```

Khi template chạy, các giá trị `name`, `description`, `owner` và `system` phải được thay bằng đầu vào đã xác thực. Không để nguyên owner giả định nếu developer chọn một nhóm khác. Chỉ dùng `lifecycle: experimental` cho dịch vụ thử nghiệm; quy trình chuyển sang lifecycle khác cần có chủ sở hữu và tiêu chí rõ ràng.

**Bước 4. Thiết kế biểu mẫu đầu vào.** Tạo biểu mẫu với các trường trong hợp đồng ở Hoạt động 1. Thêm kiểm tra định dạng tên, danh sách runtime được hỗ trợ và lựa chọn owner/system lấy từ catalog nếu nền tảng hỗ trợ. Hiển thị mô tả ngắn cạnh các trường như exposure và data classification để developer hiểu tác động của lựa chọn.

**Bước 5. Tạo nội dung khởi tạo.** Template cần sinh ra mã nguồn tối thiểu có health endpoint, cấu hình đọc từ environment variables, kiểm thử mẫu, Dockerfile hoặc build definition, catalog descriptor, pipeline, tài liệu và cấu hình quan sát. Không đưa endpoint, credential hoặc URL nội bộ nhạy cảm cố định vào mã nguồn mẫu. Cấu hình theo môi trường nên được truyền qua secret manager hoặc cấu hình runtime.

**Bước 6. Đăng ký catalog.** Sau khi repository được tạo, template cần cung cấp đường dẫn tới repository và đăng ký `catalog-info.yaml` với catalog. Kiểm tra catalog có thể đọc được entity và hiển thị đúng owner, system, loại dịch vụ, vòng đời cùng liên kết tài liệu. Nếu đăng ký catalog thất bại, trả thông báo có thể hành động và chỉ rõ bước cần chạy lại.

**Bước 7. Kiểm tra tính lặp lại.** Tạo hai dịch vụ thử nghiệm với tên và owner khác nhau. Xác minh tên, metadata, pipeline và tài liệu được thay đúng; không có giá trị của dịch vụ đầu tiên bị sót trong dịch vụ thứ hai. Thử nhập tên không hợp lệ hoặc owner không tồn tại và xác nhận template từ chối trước khi tạo repository.

**Bằng chứng:** cấu trúc repository; biểu mẫu hoặc định nghĩa template; `catalog-info.yaml` đã render; ảnh chụp hoặc bản ghi catalog hiển thị đúng entity; kết quả kiểm tra trường hợp hợp lệ và không hợp lệ.

## Hoạt động 3: Thiết kế pipeline có cổng chất lượng

Pipeline biến các kỳ vọng của golden path thành kiểm tra tự động. Mỗi cổng phải trả lời được: kiểm tra điều gì, vì sao cần kiểm tra, điều kiện đạt là gì và developer cần làm gì khi thất bại.

**Bước 1. Chọn các giai đoạn tối thiểu.**

| Giai đoạn | Kiểm tra | Điều kiện đạt |
|---|---|---|
| Validate | Cấu trúc repository, metadata, định dạng cấu hình | Tệp bắt buộc tồn tại; owner và tên hợp lệ |
| Test | Unit test và kiểm tra cơ bản | Tất cả kiểm thử bắt buộc thành công |
| Security | Secret, dependency và cấu hình rủi ro | Không có phát hiện vượt ngưỡng chính sách |
| Build | Đóng gói artifact hoặc container image | Build thành công và có định danh phiên bản |
| Publish | Đẩy artifact vào registry phát triển | Danh tính pipeline có quyền tối thiểu cần thiết |
| Deploy dev | Triển khai sandbox nếu được bật | Rollout hoàn tất và health check đạt |
| Verify | Kiểm tra endpoint và telemetry | Có phản hồi đúng và tín hiệu quan sát được |

Không phải mọi môi trường đều cần publish và deploy trong lần đầu. Tuy nhiên, pipeline cần nêu rõ bước nào được thực thi, bước nào chưa cấu hình và điều kiện để bật chúng.

**Bước 2. Tạo workflow minh họa.** Nếu dùng GitHub Actions, `.github/workflows/ci.yml` có thể bắt đầu như sau:

```yaml
name: service-ci

on:
  pull_request:
  push:
    branches:
      - main

permissions:
  contents: read

jobs:
  validate-test-build:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout source
        uses: actions/checkout@v4

      - name: Validate service metadata
        run: ./scripts/validate-catalog.sh

      - name: Run tests
        run: ./scripts/test.sh

      - name: Run security checks
        run: ./scripts/security-scan.sh

      - name: Build container
        run: docker build -t orders-api:${{ github.sha }} .
```

Đây là khung để diễn giải thứ tự và trách nhiệm của các bước. Trước khi dùng trong hệ thống thật, hãy pin action theo phiên bản hoặc commit SHA được tổ chức phê duyệt, bổ sung kiểm tra license và image theo chính sách, cấu hình cache phù hợp, xuất test report và lưu artifact khi cần. Các script phải tồn tại và trả exit code khác 0 khi kiểm tra thất bại. Không để một lệnh placeholder luôn trả thành công.

**Bước 3. Quy định cổng merge.** Đặt các job bắt buộc làm điều kiện merge vào nhánh chính. Pull request phải chạy validate, test và security. Build phải tạo artifact có thể truy nguyên về commit. Nếu kiểm tra bảo mật có ngoại lệ, ngoại lệ cần có người phê duyệt, lý do, phạm vi và thời hạn; không tắt toàn bộ bước quét để xử lý một phát hiện đơn lẻ.

**Bước 4. Xử lý secret và quyền.** Dùng cơ chế secret của CI hoặc secret manager. Không đặt token trong YAML, file template hay biến môi trường được in ra log. Tách danh tính pipeline với danh tính runtime. Chỉ cấp quyền publish cho job cần publish và chỉ cấp quyền deploy vào namespace phát triển được chỉ định. Với workflow có thể chạy từ fork, không cấp secret ghi hoặc deploy cho pull request không tin cậy.

**Bước 5. Kiểm tra lỗi có chủ đích.** Tạm thời làm sai metadata hoặc tạo một test thất bại trong nhánh thử nghiệm. Xác nhận pipeline dừng ở đúng cổng, chỉ ra tệp hoặc bước lỗi và không publish/deploy artifact chưa đạt. Khôi phục thay đổi sau khi thu bằng chứng.

**Bằng chứng:** workflow; kết quả pipeline thành công; ít nhất một lần kiểm tra thất bại có thông báo rõ; cấu hình quyền; bằng chứng artifact được gắn với commit nếu có registry.

## Hoạt động 4: Viết tài liệu để developer tự phục vụ

Tài liệu là một phần của sản phẩm nền tảng. Repository được tạo tự động nhưng không có hướng dẫn vẫn buộc developer hỏi nhóm platform cho những việc cơ bản.

**Bước 1. Viết README theo thứ tự công việc.** `README.md` nên trả lời ngay các câu hỏi:

- Dịch vụ này làm gì và nhóm nào sở hữu?
- Bắt đầu chạy local bằng lệnh nào?
- Cần các biến cấu hình nào?
- Chạy test và lint ra sao?
- Pipeline chạy khi nào và xem kết quả ở đâu?
- Xem catalog, dashboard, log và trace tại đâu?
- Liên hệ hoặc báo sự cố qua kênh hỗ trợ nào?

Đặt lệnh có thể sao chép trong code block. Phân biệt rõ giá trị ví dụ với giá trị phải lấy từ môi trường. Không ghi secret hoặc dữ liệu nhạy cảm vào README.

**Bước 2. Viết hướng dẫn phát triển.** Trong `docs/development.md`, mô tả phiên bản runtime, công cụ cần cài, cách cài dependency, chạy local, chạy test, quy ước branch/pull request và cách xử lý lỗi phổ biến. Hướng dẫn phải khớp với pipeline và cấu hình thật. Nếu pipeline dùng một lệnh khác README, developer sẽ mất niềm tin vào golden path.

**Bước 3. Viết runbook.** Trong `docs/runbook.md`, tối thiểu có:

- Owner và mức criticality của dịch vụ.
- Dashboard, truy vấn log và cách tìm trace theo request hoặc trace ID.
- Health/readiness endpoint và ý nghĩa trạng thái.
- Cách kiểm tra lỗi tăng, độ trễ cao và cạn tài nguyên.
- Các bước giảm thiểu an toàn, ví dụ rollback phiên bản trong môi trường phát triển.
- Điều kiện escalations và nơi liên hệ nhóm sở hữu.
- Các hành động cần tránh, như xóa dữ liệu hoặc thay đổi production khi chưa có quy trình phê duyệt.

Viết từng bước theo dạng “quan sát gì → kiểm tra ở đâu → hành động được phép → cách xác nhận đã phục hồi”. Tránh chỉ ghi “liên hệ DevOps” mà không cung cấp thông tin chẩn đoán.

**Bước 4. Liên kết tài liệu từ catalog.** Đảm bảo entity có liên kết tới tài liệu hoặc TechDocs theo chuẩn của portal. Kiểm tra developer có thể đi từ trang dịch vụ trong catalog tới README và runbook mà không cần biết trước URL repository.

**Bằng chứng:** README, development guide, runbook; liên kết tài liệu từ catalog; một người khác có thể làm theo hướng dẫn để chạy test hoặc tìm dashboard mà không cần hỏi tác giả.

## Hoạt động 5: Thêm cấu hình observability có thể tái sử dụng

Golden path cần tạo ra dịch vụ có thể quan sát ngay từ lần triển khai đầu tiên. Chuẩn hóa service identity và telemetry giúp nhóm vận hành so sánh các dịch vụ, truy vết yêu cầu và phát hiện suy giảm.

**Bước 1. Chuẩn hóa danh tính.** Cấu hình ứng dụng xuất telemetry với các thuộc tính nhất quán:

- `service.name=orders-api`
- `service.namespace=commerce` hoặc namespace tổ chức đã quy định
- `deployment.environment.name=development`
- `service.version` gắn với phiên bản hoặc commit
- `service.instance.id` nếu backend cần phân biệt từng instance

Các giá trị này phải được lấy từ metadata hoặc cấu hình triển khai để tránh sai khác giữa catalog, log và metrics. Không đưa user ID, email, token, order ID hoặc dữ liệu cá nhân vào nhãn metric.

**Bước 2. Cấu hình ứng dụng gửi telemetry.** Với SDK OpenTelemetry, các biến môi trường minh họa có thể là:

```bash
OTEL_SERVICE_NAME=orders-api
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=development
```

Endpoint và protocol phải khớp với collector của môi trường. Với ứng dụng thật, cấu hình SDK theo runtime được chọn và kiểm tra rằng request được tạo span, lỗi được ghi nhận, metrics được xuất. Không bật debug logging chứa payload nhạy cảm trong môi trường dùng dữ liệu thật.

**Bước 3. Tạo cấu hình collector.** Ví dụ cấu hình tối thiểu cho OpenTelemetry Collector nhận OTLP và xuất metrics theo định dạng Prometheus:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 256
  batch:

exporters:
  prometheus:
    endpoint: 0.0.0.0:9464

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [prometheus]
```

Cấu hình này minh họa luồng metrics. Trong môi trường thực tế, hãy cấu hình riêng pipeline logs và traces theo backend đang dùng, giới hạn tài nguyên collector, bảo vệ endpoint và kiểm soát network policy. Không mở endpoint collector ra Internet công cộng.

**Bước 4. Khai báo scrape target.** Nếu Prometheus scrape exporter ở collector, thêm cấu hình tương ứng, ví dụ:

```yaml
scrape_configs:
  - job_name: orders-api-otel
    static_configs:
      - targets:
          - otel-collector:9464
```

Tên host và port cần khớp DNS/service trong môi trường. Kiểm tra target ở trạng thái healthy và xác nhận metrics thực tế xuất hiện. Tên metric phụ thuộc SDK, semantic convention và cấu hình exporter; hãy dùng tên đã quan sát được trong môi trường thay vì giả định rằng mọi runtime xuất cùng một tên.

**Bước 5. Chọn tín hiệu và dashboard.** Bắt đầu với nhóm tín hiệu RED cho HTTP service:

- **Rate:** số request theo thời gian, phân tách theo route đã chuẩn hóa nếu cần.
- **Errors:** số và tỷ lệ request lỗi, đặc biệt nhóm mã 5xx.
- **Duration:** độ trễ p50, p95 và p99.

Bổ sung CPU, memory, restart và saturation để nhận biết vấn đề tài nguyên. Dashboard nên có bộ lọc theo service, environment và version; không tạo label từ giá trị có cardinality cao như URL chứa ID động.

**Bước 6. Định nghĩa SLI/SLO và cảnh báo.** Ví dụ mục tiêu khởi đầu trong sandbox: theo dõi tỷ lệ request thành công và p95 latency; thử nghiệm cảnh báo khi tỷ lệ 5xx vượt 2% liên tục 10 phút trong điều kiện có đủ lưu lượng. Đây chỉ là ngưỡng minh họa, không phải cam kết SLO cho production. Khi chọn ngưỡng thật, cần dựa trên mức độ quan trọng của dịch vụ, lưu lượng, kỳ vọng người dùng và lịch sử vận hành. Cảnh báo phải có liên kết dashboard, runbook, owner và mức độ ưu tiên.

**Bước 7. Kiểm chứng telemetry.** Gửi một request thành công và một request tạo lỗi có kiểm soát tới dịch vụ thử nghiệm. Xác nhận metrics tăng tương ứng, trace liên kết được với request và log có service identity cùng trace ID nếu ứng dụng hỗ trợ. Kiểm tra dữ liệu xuất ra không chứa thông tin nhạy cảm.

**Bằng chứng:** cấu hình SDK/collector; scrape target healthy; dashboard có dữ liệu; một trace mẫu; một cảnh báo thử nghiệm hoặc mô tả rule; kết quả rà soát nhãn và dữ liệu nhạy cảm.

## Hoạt động 6: Kiểm chứng golden path từ đầu đến cuối

Đến đây, từng cấu phần đã có bản nháp. Bây giờ hãy kiểm tra xem developer có thể đi qua toàn bộ hành trình mà không phải tự ghép các phần bằng thao tác thủ công hay không.

**Bước 1. Tạo dịch vụ mới.** Mở portal/scaffolder hoặc chạy quy trình tạo template trong môi trường thử nghiệm. Nhập `orders-api`, owner, system, runtime và phân loại dữ liệu. Lưu lại đầu vào đã dùng. Nếu thực hiện thủ công, ghi rõ bước nào được mô phỏng.

**Bước 2. Kiểm tra repository được sinh.** Xác nhận có catalog descriptor, workflow, README, development guide, runbook, thư mục deploy, observability và mã nguồn khởi tạo. Tìm các placeholder chưa được render, ví dụ `<service-name>`, `TODO_OWNER` hoặc tên dịch vụ cũ. Mỗi placeholder còn lại phải có lý do và hướng dẫn xử lý.

**Bước 3. Kiểm tra catalog.** Mở entity vừa đăng ký. Đối chiếu tên, mô tả, owner, system, lifecycle và liên kết repository/tài liệu. Nếu catalog không tìm thấy entity, kiểm tra file descriptor, quyền đọc repository và bước đăng ký.

**Bước 4. Chạy pipeline.** Tạo pull request nhỏ để kích hoạt validate, test và security. Xác nhận các bước bắt buộc chạy và báo cáo có thể truy nguyên. Sau khi merge vào nhánh thử nghiệm, xác nhận build tạo artifact có version gắn với commit. Chỉ bật deploy dev khi namespace và quyền đã được kiểm tra.

**Bước 5. Xác minh ứng dụng và telemetry.** Nếu có môi trường chạy, gọi health endpoint, tạo một request thành công và một request lỗi có kiểm soát. Xác nhận dashboard cập nhật và runbook dẫn tới đúng nơi xem log/trace. Nếu không có môi trường chạy, đánh dấu phần này là chưa kiểm chứng end-to-end và nêu bằng chứng tĩnh bạn đã kiểm tra.

**Bước 6. Thử đường đi lỗi.** Dùng nhánh thử nghiệm để nhập owner không tồn tại hoặc làm một kiểm tra bắt buộc thất bại. Xác nhận template/pipeline chặn đúng bước, thông báo cho biết cách khắc phục và artifact chưa đạt không được publish/deploy. Khôi phục repository về trạng thái hợp lệ.

**Bước 7. Đánh giá trải nghiệm developer.** Nhờ một người chưa tạo template thực hiện theo README và portal. Ghi lại thời gian hoàn thành, số lần phải hỏi trợ giúp, trường biểu mẫu khó hiểu, bước không có phản hồi và thông tin thiếu trong runbook. Dùng kết quả này để cập nhật backlog của golden path.

### Checklist nghiệm thu

| Hạng mục | Đạt khi |
|---|---|
| Hợp đồng đầu vào | Trường bắt buộc, định dạng, mặc định và chính sách được mô tả |
| Template | Sinh đúng cấu trúc và thay đúng giá trị theo từng dịch vụ |
| Catalog | Entity hiển thị đúng tên, owner, system và liên kết |
| Pipeline | Validate, test, security và build chạy; lỗi bắt buộc chặn luồng |
| Artifact | Có thể truy nguyên về commit; publish chỉ dùng quyền cần thiết |
| Tài liệu | Developer biết cách chạy, test, tìm dashboard và xử lý sự cố cơ bản |
| Observability | Service identity thống nhất; có metrics và đường dẫn tới log/trace |
| An toàn | Không có secret trong Git/log; thử nghiệm giới hạn trong sandbox |
| Trải nghiệm | Người mới có thể hoàn thành luồng và biết nơi nhận hỗ trợ |

## Hoạt động 7: Đóng gói, quản lý phiên bản và cải tiến golden path

Một golden path sẽ thay đổi khi runtime, chính sách bảo mật, pipeline hoặc cách triển khai thay đổi. Nhóm nền tảng cần quản lý nó như một sản phẩm có vòng đời.

**Bước 1. Ghi phiên bản và người sở hữu.** Ghi phiên bản template, ngày phát hành, nhóm owner, runtime được hỗ trợ và thay đổi chính. Khi template thay đổi, xác định thay đổi nào áp dụng cho repository mới và thay đổi nào cần migration cho repository hiện có.

**Bước 2. Định nghĩa ngoại lệ.** Một số dịch vụ có yêu cầu riêng về network, dữ liệu hoặc runtime. Tạo cơ chế khai báo ngoại lệ với lý do, owner phê duyệt, phạm vi và ngày xem xét lại. Không biến ngoại lệ thành một nhánh template không được duy trì.

**Bước 3. Chọn chỉ số sử dụng và chất lượng.** Theo dõi số dịch vụ được tạo từ template, tỷ lệ pipeline thành công lần đầu, thời gian từ yêu cầu đến lần deploy dev đầu tiên, tỷ lệ dịch vụ có owner hợp lệ, tỷ lệ có dashboard/runbook và số lần developer cần hỗ trợ. Kết hợp số liệu với phỏng vấn để hiểu nguyên nhân, tránh tối ưu chỉ theo số lượt sử dụng.

**Bước 4. Tạo backlog cải tiến.** Xếp hạng vấn đề theo mức ảnh hưởng tới developer và rủi ro vận hành. Ví dụ: nếu nhiều repository thiếu owner, cải thiện bước chọn owner; nếu pipeline thường lỗi do runtime version, cập nhật template và tài liệu cùng lúc; nếu dashboard không có dữ liệu, bổ sung kiểm tra telemetry vào bước verify.

**Bằng chứng:** phiên bản và owner của template; quy tắc xử lý ngoại lệ; bộ chỉ số theo dõi; ít nhất ba cải tiến được xếp ưu tiên kèm lý do.

## Dọn dẹp môi trường thử nghiệm

Sau khi lưu bằng chứng:

1. Xóa repository, branch, namespace hoặc workload thử nghiệm nếu chúng không cần được giữ lại cho buổi đánh giá.
2. Thu hồi token và credential tạm đã tạo; kiểm tra secret không bị commit vào lịch sử Git.
3. Xóa image thử nghiệm khỏi registry nếu chính sách yêu cầu và không còn consumer.
4. Gỡ scrape target, dashboard hoặc alert thử nghiệm nếu chúng dùng chung workspace và gây nhiễu dữ liệu.
5. Giữ lại bản hợp đồng, cấu trúc template và kết quả kiểm chứng trong khu vực tài liệu học tập; không lưu dữ liệu telemetry có chứa thông tin nhạy cảm.

Nếu môi trường dùng chung, xác nhận owner của tài nguyên trước khi xóa. Không xóa namespace, dashboard hoặc secret dùng chung chỉ vì chúng xuất hiện trong bài tập.

## Xử lý sự cố thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| Template không tạo được repository | Thiếu quyền, tên repository đã tồn tại hoặc đầu vào không hợp lệ | Đọc lỗi của từng bước; kiểm tra quyền tạo repo, quy tắc tên và trường bắt buộc |
| Catalog không hiển thị dịch vụ | Descriptor sai schema, owner/system không tồn tại hoặc đăng ký thất bại | Kiểm tra `catalog-info.yaml`, entity reference và log của bước register |
| Pipeline báo thiếu script | Template không sinh script hoặc workflow dùng sai đường dẫn | So sánh cây thư mục với workflow; thêm script thật và kiểm tra exit code |
| Pipeline chạy nhưng luôn thành công | Script bỏ qua lỗi hoặc không truyền exit code | Cho kiểm tra trả lỗi có chủ đích; bật chế độ dừng khi lệnh thất bại và sửa script |
| Pipeline không truy cập được registry | Credential sai, hết hạn hoặc quyền quá rộng/hẹp | Kiểm tra secret store và quyền của đúng job; cấp lại quyền tối thiểu trong sandbox |
| Build thành công nhưng deploy thất bại | Image tag, cấu hình môi trường hoặc quyền namespace không khớp | Đối chiếu tag artifact, manifest và service account; kiểm tra rollout events |
| Dashboard không có dữ liệu | SDK chưa khởi tạo, endpoint sai hoặc collector không nhận OTLP | Kiểm tra cấu hình runtime, collector logs, receiver port và scrape target |
| Metrics có quá nhiều chuỗi thời gian | Dùng ID động hoặc URL đầy đủ làm label | Chuẩn hóa route, bỏ label có cardinality cao và rà soát thuộc tính được xuất |
| Trace không liên kết được với log | Trace context không được truyền hoặc log thiếu trace ID | Kiểm tra instrumentation và middleware; bật tương quan theo chuẩn của runtime |
| Runbook không khớp hệ thống | Tài liệu bị sao chép cũ hoặc thiếu người sở hữu | Gắn owner và phiên bản; đưa kiểm tra liên kết/tài liệu vào quy trình cập nhật template |

## Câu hỏi phản tư

1. Đầu vào nào của template thực sự cần developer cung cấp? Đầu vào nào có thể lấy an toàn từ catalog hoặc hệ thống nền tảng?
2. Nếu một template tạo repository rất nhanh nhưng pipeline thường thất bại, developer có còn xem đó là golden path không? Bạn sẽ đo và cải thiện điểm nào trước?
3. Những chính sách nào nên được áp dụng bắt buộc trong template/pipeline, và ngoại lệ nào cần có quy trình phê duyệt?
4. Làm thế nào để giữ catalog, README, runbook và telemetry nhất quán khi tên dịch vụ hoặc owner thay đổi?
5. Chỉ số nào cho thấy golden path đang giảm thời gian chờ và tăng khả năng tự phục vụ thay vì chỉ tăng số repository được tạo?
6. Khi thêm runtime mới, nhóm nền tảng cần cập nhật những thành phần nào và kiểm chứng tương thích ra sao?
7. Nếu developer bỏ qua golden path, dữ liệu phản hồi nào giúp phân biệt nhu cầu hợp lệ với một trải nghiệm nền tảng còn khó sử dụng?

## Tiêu chí hoàn thành

Bài thực hành hoàn tất khi bạn có hợp đồng golden path, template và repository mẫu; pipeline thể hiện rõ các cổng chất lượng; README, hướng dẫn phát triển và runbook có thể sử dụng; cấu hình observability xác định được service identity, metrics và đường dẫn log/trace; đồng thời có kết quả kiểm chứng cả trường hợp thành công lẫn thất bại. Ghi rõ phần nào đã chạy thực tế, phần nào chỉ được mô phỏng và bước tiếp theo cần môi trường hoặc quyền truy cập bổ sung.

Golden path chỉ có giá trị khi developer có thể dùng nó để hoàn thành công việc và nhóm nền tảng có thể duy trì nó qua thời gian. Hãy xem phản hồi của người dùng, lỗi pipeline, mức độ đầy đủ của catalog và chất lượng telemetry là đầu vào cho vòng cải tiến tiếp theo.

