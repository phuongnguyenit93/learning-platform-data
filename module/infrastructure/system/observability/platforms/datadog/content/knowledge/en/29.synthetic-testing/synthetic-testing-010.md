# Tích hợp Continuous Testing vào CI/CD

Một bản build thành công mới chứng minh mã nguồn đã đi qua những kiểm tra của quá trình build. Nó chưa chứng minh phiên bản được triển khai có thể đăng nhập, đọc dữ liệu hoặc hoàn thành hành trình quan trọng từ góc nhìn bên ngoài ứng dụng.

Continuous Testing đưa Synthetic tests vào quá trình phát hành. Pipeline triển khai một phiên bản, chờ môi trường sẵn sàng, chạy tập kiểm tra phù hợp rồi dùng kết quả để quyết định có tiếp tục hay không. Giá trị của bước này nằm ở mối liên hệ giữa **đúng phiên bản, đúng môi trường, đúng bài kiểm tra và quyết định phát hành**.

Bài học dùng một release gate cho Catalog trên staging, với ví dụ GitHub Actions và CLI có thể chuyển sang nền tảng CI khác. Tên miền, test ID, thời gian và chính sách trong ví dụ đều là dữ liệu học tập. Những đoạn cấu hình có placeholder phải được thay bằng thông tin của môi trường được phép sử dụng.

## 1. Continuous Testing bổ sung điều gì cho pipeline?

Datadog cho phép chạy lại Synthetic tests theo yêu cầu qua CLI hoặc API trong CI/CD. Có thể dùng kết quả trước khi phát hành rộng hoặc kiểm tra ngay sau triển khai. Việc thu thập số liệu pipeline bằng CI Visibility là một phạm vi khác. [Continuous Testing and CI/CD](https://docs.datadoghq.com/continuous_testing/cicd_integrations/).

Ba lớp kiểm tra có thể cùng tồn tại:

| Lớp | Thời điểm thường dùng | Điều được kiểm tra |
| --- | --- | --- |
| Unit/integration tests của ứng dụng | Trước hoặc trong build | Logic, thành phần và hợp đồng trong môi trường kiểm thử |
| Continuous Testing với Synthetic tests | Sau khi có môi trường chạy được | Endpoint hoặc hành trình của phiên bản vừa triển khai |
| Synthetic Monitoring theo lịch | Khi môi trường đang vận hành | Khả năng hoạt động liên tục từ các vị trí đã chọn |

Không cần biến mọi Synthetic test thành điều kiện chặn mọi commit. Một bộ kiểm tra nhỏ, rõ mục tiêu và có thể giải thích thường thích hợp cho release gate hơn một tập hành trình dài chưa ổn định.

Một mô hình phát hành:

```mermaid
flowchart TD
    B["Build và kiểm tra mã"]
    D["Triển khai candidate hoặc staging"]
    R["Chờ readiness"]
    V["Kiểm tra đúng phiên bản"]
    T["Chạy các Synthetic tests bắt buộc"]
    E{"Có đủ kết quả đạt?"}
    P["Cho phép bước phát hành tiếp theo"]
    H["Dừng và phân loại lỗi"]
    A["Lưu batch URL và báo cáo"]

    B --> D --> R --> V --> T --> E
    E -->|"Có"| P
    E -->|"Không hoặc chưa biết"| H
    T --> A
    H --> A
```

Sơ đồ mô tả một chính sách. CLI hoặc action chạy test không tự tạo quy trình triển khai, rollback hay quyền phê duyệt của tổ chức. Pipeline phải nối các bước đó bằng quan hệ phụ thuộc rõ ràng.

## 2. Xác định hợp đồng của release gate

Trong ví dụ, đội Catalog muốn bảo vệ hai điều kiện:

1. Endpoint phiên bản của staging trả đúng commit vừa triển khai.
2. Hành trình tìm sản phẩm mẫu hiển thị đúng kết quả.

Bản thiết kế ngắn:

```text
Môi trường:          staging
Base URL:           https://staging.shop.example.com
Candidate version:  commit SHA đầy đủ của artifact vừa triển khai
Test bắt buộc:      API version + browser catalog lookup
Vị trí thực thi:    các location đã được cấu hình phù hợp
Kết quả đạt:        đủ test bắt buộc có kết quả hợp lệ và đạt
Kết quả chưa biết:  dừng gate, điều tra hạ tầng thực thi
Bằng chứng:         batch URL, JUnit, commit và deployment identity
Owner:              đội Catalog cùng đội nền tảng CI
```

Một release gate cần trả lời được:

| Câu hỏi | Ví dụ bằng chứng |
| --- | --- |
| Đã kiểm tra artifact nào? | Commit/build ID và image digest từ bước triển khai |
| Đã kiểm tra ở đâu? | Base URL, môi trường, location |
| Đã kiểm tra những gì? | Test ID, tên test, quy tắc blocking |
| Kết quả có mới không? | Batch ID, thời điểm thực thi, CI run/attempt |
| Có thực sự được chạy không? | Số test được chọn, skipped, missing, kết quả từng run |
| Ai xử lý khi thất bại? | Owner ứng dụng, owner test và runbook |

Tên job “E2E passed” không thay thế những bằng chứng này. Đặc biệt, một job chạy thành công nhưng không chọn được test nào chưa chứng minh hành trình hoạt động.

## 3. Chọn tập test theo mục tiêu phát hành

### 3.1. Chọn ít nhưng bảo vệ đúng đường quan trọng

Một phân lớp gợi ý:

| Tập kiểm tra | Vai trò trong pipeline | Ví dụ |
| --- | --- | --- |
| Smoke bắt buộc | Chặn bước tiếp theo khi thất bại | Đúng phiên bản, đăng nhập, đọc sản phẩm mẫu |
| Regression mở rộng | Chạy sau smoke hoặc theo thay đổi | Nhiều trình duyệt, nhiều thao tác nghiệp vụ |
| Quan sát thử nghiệm | Tạo bằng chứng khi test còn được hiệu chỉnh | Journey mới hoặc đang điều tra tính chập chờn |
| Theo lịch vận hành | Quan sát môi trường lâu dài | Kiểm tra từ nhiều vùng, đường người dùng thực |

Một phép kiểm tra nội dung có thể nhanh nhưng rất có giá trị: xác nhận SKU, trạng thái và tiền tệ đúng phát hiện lỗi mà một health endpoint luôn trả `200` không phát hiện được.

Các test bắt buộc cần có dữ liệu ổn định, owner và thời gian chạy phù hợp. Đừng đưa một test thường xuyên phụ thuộc dữ liệu ngẫu nhiên vào gate rồi xử lý bằng cách cho pipeline bỏ qua mọi thất bại.

### 3.2. Public ID, test file và truy vấn tìm kiếm

Có thể lựa chọn bằng danh sách ID, file cấu hình hoặc truy vấn. Lựa chọn nào cũng cần biết tập kết quả dự kiến.

| Cách chọn | Phù hợp khi | Điều cần quản lý |
| --- | --- | --- |
| Public ID cụ thể | Gate có ít test quan trọng | ID bị xóa, thay test hoặc thay quyền truy cập |
| Test file trong repository | Muốn review danh sách và override cùng mã | Đúng đường dẫn file, đúng cấu hình, tránh override cũ |
| Search query/tag | Muốn tập test được quản lý bằng metadata | Tag thiếu/sai, tập kết quả thay đổi ngoài dự kiến |

Ví dụ truy vấn học tập:

```text
tag:"gate:release" tag:"service:catalog-api" tag:"env:staging"
```

Hãy dựng và kiểm tra truy vấn trên danh sách test của tổ chức trước khi đưa vào CI. Với gate quan trọng, lưu lại tập ID được chọn hoặc có cách đối chiếu với tập bắt buộc.

Không nên chọn “tất cả test trong tổ chức” chỉ vì CLI hỗ trợ tìm kiếm. Điều đó có thể làm pipeline chạy test của dịch vụ khác, thêm tải, tốn thời gian và tạo kết quả không liên quan.

### 3.3. Số test không luôn bằng số kết quả

Một test có thể chạy ở nhiều location hoặc thiết bị. Vì vậy, `passed-count` của các kết quả không nhất thiết bằng số public ID.

Đừng viết điều kiện “có hai kết quả passed là đủ” khi một test duy nhất có thể tạo hai kết quả ở hai location. Cần bảo vệ đủ **tập test bắt buộc và cấu hình thực thi của từng test**.

Trong ví dụ, danh sách hai test được quản lý tường minh, cả hai có quy tắc blocking và không dùng lại kết quả cũ cho gate. Nếu chọn bằng tag, cần thêm cơ chế đối chiếu phạm vi phù hợp.

## 4. Kiểm tra đúng phiên bản và đúng môi trường

### 4.1. Readiness và version là hai điều kiện riêng

Giả sử pipeline vừa triển khai commit `A`, nhưng load balancer vẫn trả phiên bản `B`. Một health endpoint trả `200` có thể làm readiness đạt, trong khi phép kiểm tra nghiệp vụ lại đang chạy trên bản cũ.

Thiết kế endpoint phiên bản cho bài mẫu:

```json
{
  "service": "catalog-api",
  "version": "<COMMIT_SHA_CUA_ARTIFACT>",
  "environment": "staging"
}
```

Test API cần kiểm tra status phù hợp và trường version bằng `EXPECTED_VERSION` do pipeline truyền. Có thể dùng assertion JSONPath tới `$.version` với giá trị mong đợi từ biến `{{EXPECTED_VERSION}}`, theo cách cấu hình được tính năng hỗ trợ.

Không chỉ kiểm tra body có chứa một chuỗi SHA ở bất kỳ đâu. Một thông báo lỗi hoặc metadata không phải phiên bản đang phục vụ cũng có thể chứa chuỗi đó.

Readiness có mục tiêu khác: môi trường đã đủ sẵn sàng để bắt đầu kiểm tra hay chưa. Chờ readiness bằng retry có giới hạn giúp tách thời gian khởi động bình thường khỏi lỗi nghiệp vụ.

### 4.2. Lấy version từ artifact đã triển khai

Trong pipeline thực, `EXPECTED_VERSION` nên xuất phát từ metadata của artifact/deployment đã thành công. Không tự lấy commit mới nhất của nhánh tại thời điểm chạy rồi mặc định đó là artifact đang được phục vụ.

Cần phân biệt:

```text
Commit của workflow hoặc repository
Commit dùng để build artifact
Artifact/image thực sự được triển khai
Phiên bản endpoint đang trả về
```

Các giá trị thường trùng nhau trong một luồng đơn giản, nhưng có thể khác khi rerun, promote artifact cũ, dùng monorepo hoặc triển khai từ một pipeline khác.

Với rollout nhiều replica, một request version thành công chưa chứng minh mọi replica đều cùng version. Nếu điều đó quan trọng cho quyết định phát hành, cần kết hợp bằng chứng rollout và kiểm tra phù hợp với cách định tuyến. Không dùng một endpoint đơn lẻ làm bằng chứng vượt quá phạm vi của nó.

### 4.3. Đổi start URL chưa đổi mọi request

Một browser test bắt đầu ở staging vẫn có thể tải JavaScript hoặc gọi API production nếu ứng dụng hardcode URL. Một multistep test cũng có thể giữ URL tuyệt đối ở bước sau.

Do đó, khi tham số hóa:

- Kiểm tra URL khởi đầu.
- Kiểm tra request API ở các bước tiếp theo.
- Kiểm tra redirect, SSO và tài nguyên giao diện.
- Xác minh dữ liệu và credential thuộc đúng môi trường.

Nếu mục tiêu là kiểm tra artifact staging nhưng backend vẫn gọi production, phải ghi rõ đó là một phép kiểm tra pha trộn. Đừng gọi kết quả là kiểm tra độc lập của toàn bộ staging.

### 4.4. Giữ candidate ổn định trong lúc gate chạy

Một môi trường staging dùng chung có thể bị pipeline khác triển khai đè giữa chừng:

```text
Pipeline A triển khai commit A
Pipeline A bắt đầu test
Pipeline B triển khai commit B lên cùng URL
Pipeline A nhận kết quả từ môi trường đã thay đổi
```

Có thể xử lý bằng môi trường preview riêng theo deployment, khóa truy cập triển khai hoặc quy trình tuần tự phù hợp. Dùng version assertion giúp phát hiện một phần tình huống này, nhưng việc quản lý vòng đời môi trường vẫn cần được thiết kế.

Không teardown preview ngay khi đã gửi yêu cầu trigger. Môi trường phải còn tồn tại trong suốt quá trình test thực thi và nhận kết quả.

## 5. Credential, quyền và nơi thực thi

### 5.1. Chuẩn bị quyền cho CI

Ví dụ GitHub Actions dùng API key và application key lưu trong secret của môi trường CI. Danh tính CI cần quyền đọc test/kết quả và quyền kích hoạt test phù hợp. Endpoint trigger CI của Datadog yêu cầu `synthetics_write`; quyền truy cập từng test cũng cần được kiểm tra. [Trigger tests from CI/CD pipelines](https://docs.datadoghq.com/api/latest/synthetics/trigger-tests-from-cicd-pipelines/).

Tách ba nhóm credential:

| Credential | Mục đích |
| --- | --- |
| Datadog API/application key | CLI/action liên lạc với Datadog |
| Tài khoản test của ứng dụng | Journey đăng nhập hoặc gọi API |
| Credential triển khai | Tạo môi trường, triển khai hoặc rollback |

Không dùng một tài khoản quản trị ứng dụng chỉ vì bài kiểm tra cần đăng nhập. Tài khoản test nên đủ thực hiện hành trình được chọn và có dữ liệu được quản lý.

Nếu tổ chức dùng phương thức xác thực ngắn hạn hoặc federation được phiên bản công cụ hỗ trợ, triển khai theo hướng dẫn tương ứng. Ví dụ dưới đây giữ cách API/application key để làm rõ luồng cơ bản; không mặc định mọi integration đều nhận cùng một loại token.

### 5.2. Chạy code không tin cậy và secret

GitHub không mặc định truyền secret cho workflow đến từ fork; một secret chưa được thiết lập có thể được tham chiếu thành chuỗi rỗng. Cần thiết kế nơi chạy gate có credential và dùng secret qua input/env phù hợp. [Using secrets in GitHub Actions](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets).

Không giải quyết việc PR từ fork thiếu secret bằng cách cho code chưa được tin cậy chạy tùy ý với credential của môi trường triển khai.

Một luồng hợp lý có thể là:

```text
PR chưa được tin cậy:
  kiểm tra mã và các bước không cần secret nhạy cảm

Sau khi có ngữ cảnh được phép:
  triển khai môi trường kiểm thử
  chạy Continuous Testing bằng danh tính CI được quản lý
```

Ghi rõ ranh giới này trong workflow và chính sách environment. Việc chọn event, branch và quyền truy cập là một phần của tích hợp, không chỉ là thêm một action.

### 5.3. CI runner không nhất thiết là nơi phát request tới ứng dụng

Với managed location, CI runner kích hoạt và chờ kết quả; worker Datadog mới là nơi thực thi request/hành trình. Vì vậy, `curl` thành công từ runner chưa chứng minh managed location tới được staging.

Chọn đường thực thi:

| Môi trường đích | Cách tiếp cận |
| --- | --- |
| Staging công khai được kiểm soát | Managed location có thể truy cập |
| Staging lâu dài trong mạng riêng | Private location có route và quyền phù hợp |
| App local hoặc preview ngắn hạn phía CI | Testing tunnel nếu phù hợp loại test và môi trường |

Testing tunnel mở đường kết nối ngắn hạn tới môi trường của client; hỗ trợ HTTP và browser tests, và thay location thực thi theo vùng tài khoản. DNS/request qua tunnel có thể tới cả localhost của máy chạy client. [Testing with proxies, firewalls, or VPNs](https://docs.datadoghq.com/continuous_testing/environments/proxy_firewall_vpn/).

`localhost` phải được hiểu theo namespace mạng của tiến trình liên quan. Ứng dụng chạy trong container khác với client có thể cần port mapping hoặc tên service đúng; không phải mọi `localhost:3000` trong CI đều trỏ tới ứng dụng cần kiểm tra.

Khi dùng tunnel hoặc private location, xác minh các đích phụ như SSO, API và tài nguyên giao diện. Giữ runner/client và môi trường sống đủ lâu để batch hoàn tất.

## 6. Chuẩn bị hai test trong Datadog

Ví dụ giả định đã có hai test:

### Test 1: API xác nhận phiên bản

```text
Tên:          Catalog - candidate version
Kiểu:         HTTP test
Đường dẫn:    /api/version
Điều kiện:    status đúng, JSON hợp lệ,
              service đúng, version = EXPECTED_VERSION
Quy tắc CI:   blocking
```

Test này kiểm tra phiên bản đang được truy cập, không thay thế mọi kiểm tra nghiệp vụ.

### Test 2: Browser tìm sản phẩm mẫu

```text
Tên:          Catalog - lookup synthetic fixture
Đường dẫn:    /catalog
Hành trình:   tương tác tìm kiếm -> chọn SKU mẫu -> đọc kết quả
Điều kiện:    đúng SKU, trạng thái và thông tin hiển thị
Dữ liệu:      fixture riêng của môi trường staging
Quy tắc CI:   blocking
```

Hành trình nên kết thúc bằng assertion trạng thái nghiệp vụ. Không kết thúc ở bước “đã click tìm kiếm” hoặc “trang có một phần tử”.

Trước khi dùng làm gate, xác nhận mỗi test đạt với môi trường đúng và thất bại với một đối chứng có chủ đích. Ví dụ trả sai version hoặc sai SKU. Việc tích hợp đúng CLI nhưng assertion quá rộng vẫn tạo một gate yếu.

Các test ghi dữ liệu cần namespace hoặc fixture theo CI run để tránh xung đột. Nếu có cleanup, thiết kế để cleanup vẫn được thực hiện khi bước giữa thất bại. Ưu tiên đường đọc cho smoke nếu nó bảo vệ đủ mục tiêu.

## 7. File cấu hình dùng chung cho action và CLI

Các file dưới đây là ví dụ để đặt trong **repository ứng dụng khi áp dụng bài học**. Chúng không yêu cầu thay cấu trúc của module tài liệu.

### 7.1. Chính sách chung trong datadog-ci.json

```json
{
  "batchTimeout": 600000,
  "failOnCriticalErrors": true,
  "failOnMissingTests": true,
  "failOnTimeout": true,
  "selectiveRerun": false,
  "defaultTestOverrides": {
    "executionRule": "blocking"
  }
}
```

Ví dụ đặt ngân sách batch mười phút. Không đưa key vào file được commit; site và credential được truyền qua CI.

Ba tùy chọn thất bại cần được chọn có chủ đích: critical errors có thể là lỗi xác thực/rate limit/hạ tầng; missing tests là không chọn được hoặc thiếu test; timeout là batch không hoàn tất trong giới hạn. `blocking`, `non_blocking`, `skipped` quyết định cách lỗi của test ảnh hưởng batch. [Continuous Testing configuration](https://docs.datadoghq.com/continuous_testing/cicd_integrations/configuration/).

Trong gate mẫu, cả ba trường hợp thiếu bằng chứng đều không được cho qua. Điều này không khẳng định ứng dụng có lỗi; nó khẳng định pipeline chưa có đủ kết quả để phát hành theo chính sách đã chọn.

### 7.2. Danh sách test trong tests/release-gate.synthetics.json

```json
{
  "tests": [
    {
      "id": "<VERSION_TEST_PUBLIC_ID>",
      "testOverrides": {
        "startUrl": "{{BASE_URL}}/api/version",
        "executionRule": "blocking"
      }
    },
    {
      "id": "<CATALOG_BROWSER_TEST_PUBLIC_ID>",
      "testOverrides": {
        "startUrl": "{{BASE_URL}}/catalog",
        "executionRule": "blocking"
      }
    }
  ]
}
```

Thay hai placeholder bằng ID thật của test đã chuẩn bị. Đây là file chọn và override các test tồn tại trong Datadog, không chứa toàn bộ định nghĩa hành trình.

Không thêm `variables.BASE_URL` cố định ở từng test rồi mong biến CI ghi đè được. Test Config có mức ưu tiên cao hơn Global Config, env và CLI đối với các override liên quan. Khi một giá trị không thay đổi như mong đợi, kiểm tra toàn bộ các lớp cấu hình. [Test files và thứ tự ưu tiên](https://docs.datadoghq.com/continuous_testing/cicd_integrations/configuration/#test-files).

Trong ví dụ, file test chỉ khai báo URL bằng biến và quy tắc blocking; giá trị biến do CI cung cấp.

### 7.3. Các giá trị CI cần cung cấp

```text
DD_API_KEY        secret Datadog
DD_APP_KEY        secret Datadog
DD_SITE           site Datadog của tổ chức
BASE_URL          địa chỉ staging/candidate đã được xác nhận
EXPECTED_VERSION  commit của artifact đã triển khai
```

Đối với CLI, biến site được công cụ dùng là `DATADOG_SITE`. Với GitHub Action, ví dụ truyền giá trị qua input `datadog-site`. Tên biến `DD_SITE` trong workflow bên dưới là biến cấu hình do đội tự chọn để quản lý site trong GitHub.

Giữ rõ sự khác nhau giữa tên biến của CI và tên input của công cụ. Một tên biến nhìn quen không có nghĩa mọi SDK/CLI đều tự đọc nó.

## 8. Workflow GitHub Actions mẫu

Workflow dưới đây chạy bằng `workflow_dispatch` để học cách gắn gate với một staging đã được triển khai. Người chạy nhập SHA của artifact cần kiểm tra. Trong pipeline triển khai thực, lấy giá trị từ output deployment thay cho nhập tay.

Chuẩn bị:

- Environment `staging` và chính sách truy cập phù hợp.
- Secrets `DD_API_KEY`, `DD_APP_KEY`.
- Variable `DD_SITE` chứa đúng site.
- Hai file cấu hình ở mục trước.
- Hai test thực trong Datadog với location và dữ liệu đúng.

Datadog có integration `DataDog/synthetics-ci-github-action`; ví dụ dùng bản `v4.1.1` được tài liệu hướng dẫn. Khi áp dụng, khóa phiên bản/SHA theo quy trình dependency của tổ chức. [Continuous Testing and GitHub Actions](https://docs.datadoghq.com/continuous_testing/cicd_integrations/github_actions/).

```yaml
name: Catalog staging Continuous Testing

on:
  workflow_dispatch:
    inputs:
      expected_commit:
        description: Full commit SHA of the deployed artifact
        required: true
        type: string

permissions:
  contents: read

jobs:
  synthetic_gate:
    name: Catalog Synthetic release gate
    runs-on: ubuntu-latest
    environment: staging
    timeout-minutes: 15

    env:
      BASE_URL: https://staging.shop.example.com

    steps:
      - name: Checkout test configuration
        uses: actions/checkout@v4

      - name: Validate metadata and wait for readiness
        shell: bash
        env:
          EXPECTED_COMMIT: ${{ inputs.expected_commit }}
          DD_SITE: ${{ vars.DD_SITE }}
        run: |
          set -euo pipefail

          if [[ ! "$EXPECTED_COMMIT" =~ ^[0-9a-f]{40}$ ]]; then
            echo "expected_commit must be a full lowercase commit SHA"
            exit 1
          fi

          if [[ -z "$DD_SITE" ]]; then
            echo "DD_SITE is required"
            exit 1
          fi

          mkdir -p reports

          curl --fail --silent --show-error \
            --connect-timeout 5 \
            --max-time 10 \
            --retry 6 \
            --retry-all-errors \
            --retry-delay 5 \
            --retry-max-time 90 \
            "$BASE_URL/ready" > /dev/null

      - name: Run required Datadog tests
        id: synthetics
        uses: DataDog/synthetics-ci-github-action@v4.1.1
        with:
          api-key: ${{ secrets.DD_API_KEY }}
          app-key: ${{ secrets.DD_APP_KEY }}
          datadog-site: ${{ vars.DD_SITE }}
          config-path: datadog-ci.json
          files: tests/release-gate.synthetics.json
          batch-timeout: 600000
          fail-on-critical-errors: true
          fail-on-missing-tests: true
          fail-on-timeout: true
          selective-rerun: false
          junit-report: reports/synthetics-junit.xml
          variables: |
            BASE_URL=${{ env.BASE_URL }}
            EXPECTED_VERSION=${{ inputs.expected_commit }}

      - name: Save JUnit report
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: synthetics-${{ github.run_id }}-${{ github.run_attempt }}
          path: reports/synthetics-junit.xml
          if-no-files-found: warn
          retention-days: 7

      - name: Link the Datadog batch
        if: always()
        shell: bash
        env:
          BATCH_URL: ${{ steps.synthetics.outputs.batch-url }}
        run: |
          if [[ -n "$BATCH_URL" ]]; then
            printf 'Datadog CI batch: %s\n' "$BATCH_URL" >> "$GITHUB_STEP_SUMMARY"
          else
            printf '%s\n' 'No Datadog batch URL was returned; inspect the failed step.' >> "$GITHUB_STEP_SUMMARY"
          fi
```

### 8.1. Đọc workflow theo mục đích

Bước readiness có retry giới hạn. Nó chỉ xác nhận endpoint sẵn sàng từ runner. Test API version trong Datadog tiếp tục kiểm tra đúng candidate từ nơi thực thi Synthetic.

Định dạng SHA được kiểm tra trước khi đưa vào danh sách biến của action. Đây là hợp đồng metadata của ví dụ: artifact dùng full lowercase commit SHA. Nếu hệ thống dùng định danh khác, đổi quy tắc theo hợp đồng đó.

Action không có `continue-on-error: true`. Thất bại của bước kiểm tra phải được giữ để job thất bại.

Các bước lưu báo cáo dùng `if: always()` để cố lấy bằng chứng khi test thất bại. Điều kiện này không được dùng để cho bước promote chạy sau gate thất bại.

Output `batch-url` và các input về test selection, timeout, failure policy được action công bố trong hợp đồng của phiên bản này. [Action definition v4.1.1](https://raw.githubusercontent.com/DataDog/synthetics-ci-github-action/v4.1.1/action.yml).

### 8.2. Vì sao bước upload cho phép không có file?

Nếu job dừng ngay ở readiness hoặc action chưa khởi tạo được batch, có thể chưa sinh JUnit. `if-no-files-found: warn` giúp bước thu thập bằng chứng không che mất lỗi gốc bằng một lỗi upload thứ cấp.

Điều đó không làm gate thành công: lỗi readiness/action vẫn được giữ. Nếu chính sách yêu cầu report là bằng chứng bắt buộc khi action đã hoàn tất, thêm điều kiện kiểm tra artifact/report tương ứng.

Các input `path`, `if-no-files-found` và `retention-days` thuộc action upload artifact của GitHub. [Upload Artifact v4](https://raw.githubusercontent.com/actions/upload-artifact/v4/action.yml).

### 8.3. Workflow mẫu chưa phải bước triển khai

Workflow này xác minh một staging có sẵn. Để nối vào pipeline thực:

```text
build
  -> deploy candidate
  -> truyền deployment URL và candidate version
  -> synthetic_gate
  -> promote hoặc bước quyết định tiếp theo
```

Trên GitHub Actions, job phụ thuộc dùng `needs` để yêu cầu các job trước thành công; conditional có thể làm thay đổi hành vi đó. [Using jobs in a workflow](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-jobs).

Một đoạn mô tả quan hệ, không phải job triển khai hoàn chỉnh:

```yaml
promote:
  needs: [deploy_candidate, synthetic_gate]
```

Phần triển khai thật phải truyền đúng output, dùng đúng artifact và có chính sách environment tương ứng. Không đặt một job tên “promote” chỉ in ra thông báo rồi coi như đã nối gate với hệ thống phát hành.

Nếu dùng branch protection hoặc ruleset, cấu hình kiểm tra bắt buộc đúng tên/ngữ cảnh và kiểm chứng các trường hợp job không chạy, bị skipped hoặc bị hủy. Một required check được đặt sai không bảo vệ đường phát hành mong muốn.

## 9. Dùng CLI trên GitLab, Jenkins hoặc CI khác

Cùng hợp đồng có thể triển khai bằng `datadog-ci synthetics run-tests`. Chuẩn bị CLI và Synthetics plugin tương thích, cùng Node/runtime được phiên bản đó hỗ trợ.

Luồng cài theo tài liệu bắt đầu từ package `@datadog/datadog-ci` rồi cài plugin Synthetics. [CLI setup](https://docs.datadoghq.com/continuous_testing/cicd_integrations/configuration/#install-the-package).

```bash
npm install --save-dev @datadog/datadog-ci
npx --no-install datadog-ci plugin install synthetics
```

Đây là bước thiết lập ban đầu cho repository/môi trường học tập. Trong CI vận hành, quản lý version CLI, plugin và dependency theo quy trình có thể lặp lại. Không mặc định khóa package CLI cơ sở đã khóa mọi thành phần được tải động.

Sau khi dependency sẵn sàng, một script Bash có thể là:

```bash
set -euo pipefail

test -n "$DD_API_KEY"
test -n "$DD_APP_KEY"
test -n "$DATADOG_SITE"
test -n "$BASE_URL"
test -n "$EXPECTED_VERSION"

mkdir -p reports

npx --no-install datadog-ci synthetics run-tests \
  --config datadog-ci.json \
  --files tests/release-gate.synthetics.json \
  --override variables.BASE_URL="$BASE_URL" \
  --override variables.EXPECTED_VERSION="$EXPECTED_VERSION" \
  --jUnitReport reports/synthetics-junit.xml
```

CI inject secret vào môi trường của job; script không ghi key vào file cấu hình hoặc in chúng ra log. Trước script, vẫn cần bước triển khai/readiness và xác nhận metadata giống luồng GitHub.

Giữ exit code của lệnh test. Các cách sau có thể vô hiệu hóa gate:

```bash
# Bỏ qua toàn bộ thất bại:
datadog-ci synthetics run-tests || true
```

Nếu pipe qua `tee` để lưu log, shell cần giữ lỗi của lệnh test, chẳng hạn qua `pipefail`. Trên shell khác, dùng cơ chế tương ứng; không sao chép quy tắc Bash sang PowerShell mà mặc định hành vi exit code giống nhau.

Thu thập artifact trong bước sau/finally của nền tảng CI, nhưng không chuyển trạng thái thất bại thành thành công chỉ vì report đã được lưu.

### Khi dùng API trực tiếp

Một yêu cầu trigger thành công mới chứng minh Datadog nhận yêu cầu, chưa chứng minh test đã đạt. Client API cần giữ batch ID, chờ trạng thái cuối và đọc kết quả trước khi trả exit code cho pipeline.

Thiết kế phải có timeout, xử lý lỗi API và quy tắc khi không đủ dữ liệu. Nếu chỉ gọi trigger rồi cho bước deploy tiếp tục, đó là kích hoạt kiểm tra bất đồng bộ chứ chưa phải một release gate.

## 10. Phân loại kết quả trước khi quyết định phát hành

Một cách phân loại nội bộ:

| Trạng thái logic | Ý nghĩa | Chính sách mẫu |
| --- | --- | --- |
| Đạt | Đủ bài bắt buộc có kết quả đúng và mới | Cho bước tiếp theo được xét |
| Lỗi ứng dụng/hành trình | Assertion hoặc hành vi bắt buộc không đạt | Chặn và điều tra candidate |
| Lỗi thực thi | Không đủ bằng chứng vì key, mạng, worker, hạ tầng | Chặn và điều tra đường kiểm thử |
| Không chạy đủ | Missing, skipped hoặc chọn sai tập test | Chặn và sửa cấu hình |
| Hủy/hết thời gian | Chưa hoàn tất đánh giá | Không coi là đạt |

Các trạng thái logic trong bảng dùng để thiết kế chính sách của đội, không phải danh sách enum API Datadog.

### 10.1. Non-blocking và skipped phải có mục đích

Một test đang được hiệu chỉnh có thể được để non-blocking nhằm thu thập bằng chứng mà chưa chặn pipeline. Tuy nhiên, không gọi nó là điều kiện đã bảo vệ release.

Skipped có nghĩa bài kiểm tra không được chạy. Nó không đồng nghĩa đạt, cũng không đồng nghĩa ứng dụng an toàn. Danh sách test bắt buộc cần được quản lý sao cho không vô tình chuyển sang skipped hoặc non-blocking.

Nếu phải tạm bỏ một test khỏi gate, ghi rõ owner, lý do, giới hạn thời gian và cách quan sát thay thế. Không để một ngoại lệ âm thầm trở thành cấu hình mặc định.

### 10.2. Critical error không nhất thiết là lỗi ứng dụng

Ví dụ application key không đủ quyền, rate limit hoặc đường tới Datadog có vấn đề. Gate có thể dừng đúng chính sách nhưng chưa có bằng chứng candidate sai.

Tách kết quả kỹ thuật khỏi quy trách nhiệm:

```text
Quyết định: chưa phát hành vì thiếu bằng chứng bắt buộc
Chẩn đoán:  lỗi xác thực của integration, chưa phải lỗi Catalog
Owner:     đội quản lý CI credential
```

Nếu có quy trình ngoại lệ phát hành khi hệ thống kiểm thử gặp sự cố, dùng đúng quy trình đã được tổ chức xác định. Không tự động thay mọi critical error thành passed để giữ tốc độ triển khai.

### 10.3. Batch timeout không chứng minh mọi test đã dừng

`batchTimeout` là ngân sách batch. Những run đã bắt đầu có thể tiếp tục hoàn tất; đây không phải lệnh bảo đảm hủy mọi thực thi đang diễn ra. [Synthetics CLI reference](https://raw.githubusercontent.com/DataDog/datadog-ci/master/packages/plugin-synthetics/README.md).

Do đó, khi pipeline hết thời gian hoặc bị hủy, cần xử lý vòng đời môi trường và dữ liệu test có chủ đích. Không teardown một dependency đang được những công việc khác dùng chung chỉ vì một job CI kết thúc.

Với môi trường preview riêng, đặt thời gian tồn tại và cleanup phù hợp với khả năng có công việc đang chạy, đồng thời có giới hạn để không giữ tài nguyên vô hạn.

## 11. Timeout, retry và selective rerun

### 11.1. Có nhiều đồng hồ khác nhau

| Giới hạn | Mục đích |
| --- | --- |
| Readiness budget | Thời gian cho candidate khởi động trước kiểm tra |
| Request/step timeout | Giới hạn từng yêu cầu hoặc bước |
| Test duration/timeout | Giới hạn hành trình theo loại test |
| Batch timeout | Ngân sách cho batch CI |
| Job timeout | Giới hạn của job trên nền tảng CI |
| Preview lifetime | Thời gian môi trường còn tồn tại |

Trong workflow mẫu:

```text
Readiness:      có retry giới hạn quanh khoảng khởi động
Batch:         10 phút
Job:           15 phút
Report/cleanup: phải còn khoảng thời gian phù hợp
```

Các con số là ví dụ. Chọn job timeout ngắn hơn batch timeout có thể khiến client bị dừng trước khi nhận kết quả. Ngược lại, batch quá dài có thể làm feedback chậm và giữ preview không cần thiết.

Thời gian batch còn chịu ảnh hưởng chờ năng lực, số test, location, device, retry và duration từng test. Không chỉ lấy duration nhanh nhất của một test rồi nhân số lượng.

### 11.2. Retry cần giữ bằng chứng lần đầu

Retry có thể giúp phân biệt lỗi thoáng qua, nhưng cũng có thể làm dữ liệu nghiệp vụ xung đột nếu mỗi attempt tạo cùng một đơn hoặc dùng cùng tài khoản theo cách không tương thích.

Khi rerun, ghi nhận:

- Test/candidate nào đã thất bại.
- Đã chạy lại bao nhiêu lần.
- Điều kiện dữ liệu và môi trường có thay đổi không.
- Có kết quả chập chờn cần xử lý riêng không.

Không chạy lại đến khi xanh rồi chỉ giữ lần cuối. Một đường thanh toán lỗi một phần số lần thực thi vẫn có thể là lỗi thật dù có một lần đạt.

### 11.3. Selective rerun và yêu cầu bằng chứng mới

Selective rerun có thể không chạy lại test đã đạt cho cùng commit trong batch trước. Action có các count cho kết quả đã đạt trước và test bị bỏ qua. [Synthetics GitHub Action outputs](https://raw.githubusercontent.com/DataDog/synthetics-ci-github-action/v4.1.1/action.yml).

Điều này hữu ích để giảm công việc lặp, nhưng cần xem định nghĩa “cùng điều kiện”. Cùng commit có thể được triển khai sang URL khác, dùng config khác, fixture khác hoặc feature flag khác.

Gate mẫu đặt `selective-rerun: false` để yêu cầu chạy lại toàn bộ tập đã chọn. Đây là quyết định của ví dụ nhằm có bằng chứng mới cho candidate, không phải quy tắc mọi pipeline đều phải dùng.

Nếu dùng selective rerun, cần giải thích tại sao kết quả cũ vẫn áp dụng được cho quyết định phát hành hiện tại. Commit giống nhau chưa đủ để tự suy ra mọi phụ thuộc giống nhau.

## 12. Parallelization, private worker và chi phí

Datadog có cấu hình parallelization cho Continuous Testing; việc thay đổi có yêu cầu quyền tương ứng. Tăng số job CI không tự làm tăng giới hạn thực thi trong Datadog. [Continuous Testing Settings](https://docs.datadoghq.com/continuous_testing/settings/).

Nếu chạy qua private location, còn cần đủ slot và tài nguyên worker. Một batch bị chậm vì worker nhận việc muộn khác với ứng dụng trả lời chậm.

Một xấp xỉ để lập kế hoạch:

```text
Thời gian phục vụ lý tưởng
    ≈ tổng thời gian chiếm năng lực của các run
      / số run có thể thực thi song song
```

Ví dụ có 12 browser runs, mỗi run khoảng 40 giây:

```text
Tổng công việc:          12 × 40 = 480 run-giây
Với 4 mức song song:     tối thiểu xấp xỉ 120 giây
```

Đây chỉ là mô hình sơ bộ. Test không dài bằng nhau, công việc có thể tới cùng lúc, có retry và còn overhead. Không dùng phép chia này làm cam kết thời gian chính xác.

Số thực thi có thể tăng theo:

- Số lần pipeline chạy hoặc rerun.
- Số test được chọn.
- Số location và thiết bị.
- Retry.
- Nhiều pipeline chạy đồng thời trên cùng nguồn lực.

Ước lượng này giúp hiểu tải, không thay bảng giá hoặc hóa đơn của gói sử dụng. Theo dõi dữ liệu usage và thời gian feedback thực tế khi quyết định lịch, tập smoke và mức song song.

Tách một bộ smoke ngắn cho thay đổi thường xuyên, bộ mở rộng cho mốc thích hợp và kiểm tra theo lịch cho vận hành có thể giúp cân bằng tốc độ và độ bao phủ. Việc tách phải theo rủi ro của ứng dụng, không chỉ để giảm số lần chạy.

## 13. Lưu bằng chứng và liên kết với điều tra vận hành

Một báo cáo CI hữu ích nên nối được:

```text
Repository + commit
  -> CI run + attempt
  -> artifact/deployment identity
  -> base URL + môi trường
  -> Datadog batch
  -> test/result cụ thể
  -> lỗi/assertion và bằng chứng liên quan
```

Giữ batch URL trong summary của CI. JUnit giúp nền tảng CI hiển thị kiểm tra; kết quả Datadog thường cung cấp ngữ cảnh sâu hơn về bước, location, timing hoặc tài nguyên liên quan.

Không coi JUnit là bản sao đầy đủ mọi bằng chứng. Khi lỗi cần ảnh chụp bước, request hoặc trace, mở result tương ứng theo quyền truy cập.

Lưu report/artifact với thời gian đủ phục vụ điều tra và theo chính sách dữ liệu. Không in nguyên raw result, body hoặc biến nhạy cảm vào summary chỉ để thuận tiện.

Nếu có log hoặc APM trace của candidate, tương quan theo thời điểm, môi trường, request ID và version. Không mặc định mọi request của test đều có trace được lưu, hoặc một trace gần thời điểm chính là trace của lần thất bại.

### Chạy trong CI khác với trạng thái monitor theo lịch

CI/CD-triggered runs không tham gia đánh giá cảnh báo Synthetic monitor như scheduled runs. Vì vậy, không dùng monitor hiện đang xanh làm bằng chứng rằng batch của candidate đạt; cũng không chờ monitor phát thông báo mới chặn pipeline. [Understanding Synthetic Monitor Alerting](https://docs.datadoghq.com/synthetics/guide/how-synthetics-monitors-trigger-alerts/).

Batch CI trả lời câu hỏi về lần kiểm tra cho candidate. Monitor theo lịch trả lời câu hỏi vận hành liên tục theo chính sách riêng. Hai nguồn bổ sung nhau nhưng không thay thế nhau.

## 14. Đặt gate trước promote và thiết kế rollback có điều kiện

### 14.1. Trước phát hành rộng

Một mô hình:

```text
Build artifact một lần
  -> deploy staging/candidate
  -> kiểm tra đúng artifact
  -> smoke bắt buộc đạt
  -> promote cùng artifact
```

Nếu sau gate lại build một artifact khác, bằng chứng của candidate cũ không trực tiếp bảo vệ artifact mới. Khi có thể, promote chính artifact đã được kiểm tra và giữ định danh bất biến.

Cũng cần quản lý thời gian giữa gate và promote. Một kết quả từ nhiều giờ trước có thể không còn phản ánh trạng thái các dependency đã thay đổi.

### 14.2. Sau canary hoặc triển khai production

Có thể chạy Synthetic tests ngay sau canary để kiểm tra đường mới. Khi quyết định rollback, cần biết:

- Test có thực sự đi vào canary không?
- Kết quả có thuộc phiên bản vừa triển khai không?
- Lỗi nằm ở ứng dụng hay hệ thống thực thi test?
- Rollback có được hỗ trợ với thay đổi dữ liệu/schema hiện tại không?
- Rollback ảnh hưởng những thành phần nào?

Không tự động rollback production chỉ vì một lỗi authentication của CLI. Dừng bước tăng traffic, giữ bằng chứng và phân loại lỗi có thể phù hợp hơn tùy chính sách.

Rollback tự động là một hành động được thiết kế riêng. Nó cần giới hạn, điều kiện, owner và kiểm chứng; việc bật Continuous Testing không tự cung cấp đầy đủ các điều kiện đó.

### 14.3. Cleanup không được làm mất bằng chứng

Preview và dữ liệu test cần được thu hồi, nhưng cleanup nên diễn ra theo thứ tự giữ được thông tin cần điều tra.

Một luồng có thể là:

```text
Test hoàn tất hoặc vượt giới hạn
  -> ghi trạng thái và link kết quả
  -> lưu report/bằng chứng được phép
  -> cleanup dữ liệu riêng của run
  -> thu hồi preview theo chính sách vòng đời
```

Nếu bước giữa thất bại, cơ chế finally/always của CI nên giúp thực hiện cleanup cần thiết. Không dùng cleanup để đổi kết quả test, và không để nó xóa dữ liệu của run khác.

## 15. Các lỗi tích hợp thường gặp

| Biểu hiện | Khả năng cần kiểm tra | Cách xử lý theo mục tiêu |
| --- | --- | --- |
| Job xanh nhưng không có batch | Không chọn test, bước bị bỏ qua hoặc lỗi bị nuốt | Kiểm tra selection và exit code |
| Test đạt nhưng version cũ | URL hoặc deployment metadata sai | Kiểm tra candidate identity |
| Chỉ trigger rồi deploy tiếp | Chưa chờ kết quả batch | Thêm bước chờ và đánh giá trạng thái cuối |
| API key có nhưng lỗi quyền | App key/scope/test access không đúng | Sửa danh tính và quyền cần thiết |
| Runner curl được, Synthetic không tới | Góc nhìn mạng khác | Chọn location/tunnel và route đúng |
| Đổi BASE_URL không có tác dụng | Override ở lớp ưu tiên cao hơn | Kiểm tra Test Config và biến của test |
| Browser bắt đầu staging nhưng API tới production | URL phụ hardcode hoặc redirect | Tham số hóa và xác minh toàn bộ journey |
| Pipeline lâu hơn dự kiến | Chờ slot, nhiều location/device, retry | Xem năng lực và phạm vi chọn |
| Bỏ qua nhiều test khi rerun | Selective rerun hoặc execution rule | Kiểm tra bằng chứng cũ và phạm vi bắt buộc |
| Report không tồn tại | Lỗi trước khi sinh report | Giữ lỗi gốc, xem log/batch có hay không |
| Gate thất bại nhưng promote vẫn chạy | Dependency/conditional sai | Sửa quan hệ job, kiểm chứng đường lỗi |
| Nhiều run làm dữ liệu xung đột | Fixture chung hoặc thao tác ghi không an toàn khi song song | Tách dữ liệu theo run và cleanup |

Mỗi hàng là giả thuyết điều tra, không phải chẩn đoán tự động. Cần đọc log, batch và metadata của lần thực thi cụ thể.

Khi một hành trình thất bại, xem assertion nào sai trước khi tăng timeout. Khi pipeline thiếu bằng chứng, xem integration trước khi quy lỗi cho candidate.

## 16. Kiểm chứng gate bằng ma trận đối chứng

Một gate chỉ được kiểm tra bằng happy path có thể vẫn bị cấu hình sai ở đường thất bại.

Trong môi trường học tập, chuẩn bị các tình huống:

| Đối chứng | Điều mong đợi ở test/job | Quyết định phát hành |
| --- | --- | --- |
| Candidate đúng, hai test đạt | Có batch mới và đủ kết quả | Được xét bước tiếp theo |
| Endpoint version trả commit cũ | Test version thất bại | Chặn |
| Catalog trả sai SKU | Test nghiệp vụ thất bại | Chặn |
| Test ID không tồn tại | Báo missing/lỗi chọn test | Chặn |
| Truy vấn chọn rỗng | Không được xem là đã kiểm tra | Chặn theo chính sách |
| App key sai hoặc thiếu quyền | Integration lỗi | Chặn, phân loại hạ tầng/quyền |
| Batch vượt ngân sách | Job không được coi là đạt | Chặn |
| Một test bắt buộc bị skipped | Phát hiện phạm vi không đủ | Không coi là đủ bằng chứng |
| Chỉ upload report thành công sau lỗi test | Gate vẫn thất bại | Chặn |
| Preview bị triển khai đè | Version/metadata cho thấy không đúng candidate | Chặn hoặc chạy lại trên môi trường ổn định |
| Lần rerun cùng commit, đổi cấu hình | Kiểm tra lại theo chính sách bằng chứng mới | Không tự dựa vào kết quả cũ |

Đối chứng có thể dùng mock hoặc fixture kiểm soát, không cần làm hỏng production.

Với đường “test thất bại”, kiểm tra tận nơi quyết định cuối: job promote có thật sự không chạy hay chỉ bước Datadog chuyển đỏ? Với đường “không tìm thấy test”, kiểm tra job có trở thành xanh vì một default không mong muốn hay không?

Các đối chứng này xác nhận cơ chế tích hợp. Chúng không chứng minh toàn bộ ứng dụng không có lỗi ngoài những hành trình được chọn.

## 17. Bài thực hành từ cấu hình tới quyết định có bằng chứng

### Bước 1: Chọn một hành trình phát hành

Dùng Catalog hoặc dịch vụ học tập tương đương. Ghi môi trường, candidate identity, hai test bắt buộc, location và owner.

Sản phẩm cần có: hợp đồng gate ngắn mà người khác có thể đọc và giải thích.

### Bước 2: Chuẩn bị test và biến

Tạo hoặc chọn test version cùng một hành trình nghiệp vụ. Kiểm tra cả thành công lẫn một lỗi nội dung có chủ đích. Xác nhận URL phụ và dữ liệu đúng môi trường.

Sản phẩm cần có: test ID thật, tên rõ và dữ liệu mẫu được quản lý.

### Bước 3: Tạo cấu hình CI

Thay placeholder trong các file mẫu. Đưa credential vào secret; truyền site, base URL và version qua đúng input/env. Giữ exit code và chính sách khi thiếu kết quả.

Sản phẩm cần có: một CI run nhận được batch URL và báo cáo.

### Bước 4: Chứng minh đang kiểm tra candidate

Triển khai artifact có định danh rõ. Chạy gate với expected version đúng, sau đó thử một expected version sai trên môi trường học tập.

Sản phẩm cần có: lần đúng đạt và lần sai bị chặn bởi assertion phiên bản.

### Bước 5: Kiểm tra đường lỗi integration

Thử một ID không hợp lệ hoặc selection rỗng trong cấu hình học tập. Xác nhận pipeline không chuyển thành “đã kiểm tra thành công”.

Sản phẩm cần có: lỗi được phân loại là thiếu bằng chứng/cấu hình, có owner xử lý.

### Bước 6: Nối với bước phát hành

Tích hợp quan hệ phụ thuộc giữa deployment, gate và bước tiếp theo theo nền tảng CI. Kiểm tra đường test thất bại không cho promote chạy.

Sản phẩm cần có: bằng chứng từ hành vi pipeline, không chỉ từ tên job.

### Bước 7: Đánh giá tốc độ và phạm vi

Đo thời gian readiness, chờ thực thi, duration test và tổng job. Xem tải khi nhiều pipeline đồng thời. Điều chỉnh tập test hoặc năng lực theo dữ liệu.

Giữ lại các thông tin cần review: bộ test, candidate, kết quả, thời gian, giới hạn bằng chứng và các quyết định về blocking/retry.

### Câu hỏi tự kiểm tra

- Vì sao build thành công chưa chứng minh hành trình người dùng hoạt động?
- Một trigger API trả thành công khác gì một batch đã hoàn tất và đạt?
- Vì sao cần xác nhận version bên cạnh readiness?
- Tại sao hai kết quả passed chưa chắc chứng minh hai test bắt buộc đều chạy?
- Những lớp cấu hình nào có thể làm BASE_URL từ CI không được dùng như mong đợi?
- Khi critical error xảy ra, điều gì có thể kết luận về candidate và điều gì chưa thể kết luận?
- Vì sao không dùng monitor theo lịch làm kết quả của batch CI?
- Khi nào selective rerun có thể dùng lại bằng chứng không còn phù hợp với deployment hiện tại?
- Tại sao runner truy cập được staging chưa chứng minh worker Synthetic cũng truy cập được?
- Một bước upload artifact thành công có thể làm mất trạng thái thất bại của gate nếu workflow bị viết sai như thế nào?
- Khi dùng staging chung, pipeline khác có thể làm sai lệch bằng chứng ra sao?
- Bằng chứng nào cho thấy gate thật sự ngăn được bước phát hành tiếp theo?

Một tích hợp Continuous Testing có thể tin cậy phải giữ được chuỗi từ artifact đến kết quả và quyết định phát hành. Khi tập test được chọn đúng, candidate được xác nhận, lỗi được giữ nguyên và bằng chứng được lưu, pipeline tạo ra một điều kiện phát hành có thể giải thích và điều tra.
