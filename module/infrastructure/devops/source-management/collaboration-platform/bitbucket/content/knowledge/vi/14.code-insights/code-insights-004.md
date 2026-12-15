# Đưa kết quả quét bảo mật từ công cụ ngoài vào pull request

Trong một nhóm phát triển, pull request (PR) thường được review bằng mắt và chạy các bài kiểm thử tự động. Tuy nhiên, lỗi **dependency có lỗ hổng**, **cấu hình không an toàn**, **secret vô tình xuất hiện trong mã nguồn** hoặc những mẫu mã có nguy cơ bảo mật không phải lúc nào cũng được phát hiện qua unit test. Nhóm có thể dùng công cụ **SAST** (quét mã tĩnh), **SCA** (phân tích dependency), secret scanning hoặc IaC scanning để bổ sung một lớp kiểm soát. Vấn đề tiếp theo là: **làm sao đưa kết quả từ công cụ ngoài về ngay Bitbucket PR, thay vì buộc reviewer mở nhiều bảng điều khiển khác nhau?**

**Bitbucket Code Insights** là cơ chế hiển thị **reports** (báo cáo) và **annotations** (đánh dấu phát hiện tại tệp/dòng mã) do một integration hoặc công cụ quét cung cấp. Nhờ đó, reviewer đọc được tổng quan nguy cơ ở PR và đối chiếu phát hiện với phần mã đang được đề nghị hợp nhất.

Bài này thuộc chương **Code Insights** của mô-đun **COLLABORATION_BITBUCKET**: học cộng tác bằng workspace, repository Git, phân quyền, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook, runner và các biện pháp bảo mật. Phần thực hành nhắm tới **Bitbucket Cloud** với công cụ quét chạy ở hệ thống ngoài hoặc trong CI. Bitbucket Data Center cũng có Code Insights, nhưng endpoint, cấu trúc payload, quyền và merge checks khác Cloud; không dùng lẫn API của hai sản phẩm.

## 1. Mục tiêu học tập

Sau khi hoàn thành bài, người học có thể:

1. Phân biệt **Code Insights report**, **annotation**, **build status** và **merge check**.
2. Giải thích cách liên kết phát hiện bảo mật với **commit SHA của source branch** trong một PR.
3. Thiết kế luồng **scanner bên ngoài → chuẩn hóa finding → Bitbucket Reports REST API → PR**.
4. Tạo báo cáo `SECURITY` và gửi annotations `VULNERABILITY` qua REST API Cloud.
5. Xử lý giới hạn ID, trường dữ liệu, phân lô annotation, quét lại khi branch có commit mới và lỗi hiển thị report.
6. Thiết kế quyền cho API token hoặc integration theo nguyên tắc **ít đặc quyền nhất**.
7. Phân biệt việc **hiển thị report FAILED** với việc **thực sự ngăn PR merge**.
8. Thực hành đọc kết quả quét, xử lý false positive và đối chiếu phát hiện với quyết định review.

## 2. Code Insights đứng ở đâu trong quy trình review?

Một pipeline có thể chạy thành công nhưng không đăng kết quả chi tiết về từng tệp vào PR; ngược lại, một scanner có thể tạo hàng trăm findings trên dashboard riêng mà reviewer không biết phải bắt đầu từ đâu. Code Insights chuẩn hóa phần **trình bày kết quả** để reviewer đọc báo cáo ngay trong Bitbucket.

```mermaid
flowchart LR
    A["Developer push commit<br/>feature/SEC-42"]
    B["External scanner<br/>SAST / SCA / Secrets"]
    C["Normalize findings<br/>severity, path, line"]
    D["Code Insights REST API<br/>report + annotations"]
    E["Bitbucket PR<br/>Reports + diff"]
    F["Reviewer triage<br/>sửa / xác minh / chấp nhận rủi ro"]
    G["CI build status<br/>merge checks"]
    A --> B --> C --> D --> E --> F
    B --> G
    G --> F
```

**Code Insights không tự thực hiện quét bảo mật**. Nó nhận dữ liệu do bên tích hợp tạo ra. Kết quả có đáng tin không phụ thuộc vào scanner, rule set, phiên bản dữ liệu lỗ hổng, commit được quét, chính sách lọc false positive và cách chuyển dữ liệu vào REST API.

### 2.1. Những nguồn finding thường gặp

| Loại quét | Ví dụ dữ liệu đầu ra | Cách thể hiện phù hợp trong Code Insights |
| --- | --- | --- |
| **SAST** | Biểu thức có nguy cơ, luồng dữ liệu không được xác thực, hàm nhạy cảm. | Report tổng hợp và annotation tại đường dẫn/dòng mã xác định được. |
| **SCA / dependency scanning** | Dependency chứa CVE hoặc advisory, phiên bản bị ảnh hưởng. | Report mức độ tổng thể; annotation tại manifest/lockfile nếu có đường dẫn và dòng phù hợp. |
| **Secret scanning** | Dấu hiệu token, khóa hoặc credential bị commit. | Report về số lượng và mức nguy cơ; annotation chỉ chứa thông tin **đã che bí mật**, tuyệt đối không gửi giá trị secret. |
| **IaC scanning** | Terraform/Kubernetes cấu hình mở truy cập quá rộng. | Annotation ở dòng cấu hình liên quan và link hướng dẫn khắc phục. |
| **Container/image scanning** | Gói hệ thống dễ tổn thương trong image build. | Report tổng quan và link tới bản scan bảo mật; có thể không có dòng mã để annotate. |

Không phải mọi finding đều nên có annotation theo dòng. Nếu scanner chỉ chỉ ra một thư viện có lỗi nhưng không có dòng mã tương ứng, **report vẫn hữu ích** dù không tạo inline annotation.

## 3. Phân biệt report, annotation, CI status và merge checks

| Thành phần | Nội dung | Có quyết định được phép merge không? |
| --- | --- | --- |
| **Code Insights report** | Tên công cụ, loại report, tổng quan, kết quả PASSED/FAILED/PENDING, metric, link chi tiết. | **Không tự động chặn merge** chỉ vì `result: FAILED`. |
| **Code Insights annotation** | Finding cụ thể, severity, mô tả, đường dẫn và dòng mã nếu có. | Là dữ liệu phân tích; không tự thành điều kiện chặn merge của Cloud. |
| **Pipeline / commit build status** | Kiểm tra CI thành công, thất bại hoặc đang chạy trên commit. | Có thể dùng làm điều kiện trong merge checks. |
| **Merge checks** | Ví dụ yêu cầu số build thành công hoặc approval tối thiểu. | Khả năng **cưỡng chế** phụ thuộc gói và cấu hình Bitbucket Cloud. |
| **Branch restrictions** | Ai được push trực tiếp hoặc merge PR vào nhánh. | Ngăn đường cập nhật nhánh trái phép, bổ sung cho kiểm tra chất lượng. |

**Điểm cần nhớ:** Report `FAILED` cho reviewer biết công cụ phát hiện vấn đề hoặc chính sách quét chưa đạt; nó **không phải** nút chặn merge mặc định. Nếu yêu cầu “không được merge khi có lỗ hổng HIGH”, cần thêm **policy gate** trong CI: chuyển kết quả policy sang **build status thất bại**, cấu hình merge check về build phù hợp và bật chức năng **enforce** khi gói Bitbucket Cloud hỗ trợ. Trên gói không có cưỡng chế, merge check có thể chỉ cảnh báo; khi đó cần quy trình phê duyệt và branch restrictions để không đi vòng qua PR.

## 4. Kiến trúc tích hợp: công cụ ngoài, commit và PR

Giả sử workspace `acme-eng` có repository private `checkout-api`. Lập trình viên mở PR từ `feature/SEC-42-hardening` sang `main`; scanner tạo report cho commit nguồn `a1b2c3...`.

Đường đi dữ liệu nên là:

1. Webhook, sự kiện CI hoặc lịch quét kích hoạt scanner khi có commit mới.
2. Integration xác nhận **workspace, repo slug, PR/source branch và full commit SHA**.
3. Scanner quét chính phiên bản mã tương ứng; lưu kết quả máy đọc được, ví dụ JSON, SARIF hoặc định dạng riêng.
4. Adapter chuẩn hóa mỗi finding theo **type, severity, message, path, line, external ID**.
5. Gửi một **report** lên Code Insights REST API tại **commit SHA**.
6. Gửi các **annotations** liên kết report vừa tạo.
7. Xem Code Insights trong PR; reviewer triage, yêu cầu sửa và cập nhật PR.
8. Khi tác giả push commit mới, chạy quét lại và đăng **report/annotations cho SHA mới**.

### 4.1. Tại sao URL API dùng commit chứ không dùng PR ID?

Đường dẫn Cloud Code Insights chứa:

```text
/2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}
```

PR có thể cập nhật nhiều lần khi source branch nhận commit mới. Kết quả quét có ý nghĩa đối với **một snapshot mã cụ thể**, không phải vĩnh viễn cho mọi phiên bản của PR. Vì vậy, chỉ ghi “PR #42 đã pass hôm qua” là chưa đủ: cần xác định **commit mới nhất** và scan/build đang gắn với commit đó.

Nếu hệ thống quét checkout một merge result tạm hoặc một branch khác thay vì source commit, hãy **không gắn nhầm report với SHA của source branch**. Xác minh scanner đã phân tích đúng mã trước khi công bố kết quả; nếu không, report sẽ đưa ra bằng chứng sai cho reviewer.

### 4.2. Quy ước ID để dễ cập nhật

Mỗi report cần một **report ID duy nhất trong phạm vi commit**. Có thể chọn:

```text
securecheck-sast
securecheck-dependencies
securecheck-secrets
```

Với công cụ quét lặp lại nhiều lần trên **cùng commit**, giữ cùng report ID để **PUT** cập nhật report thay vì tạo nhiều báo cáo trùng lặp. Với các finding, nên tạo `external_id` ổn định theo ID của scanner cộng thêm đường dẫn/rule nếu cần.

Không lấy `reportId` ngẫu nhiên mỗi lần chạy nếu mục tiêu là cập nhật một report. Đồng thời, không dùng cùng ID cho hai công cụ độc lập trên cùng commit vì có thể ghi đè dữ liệu.

## 5. Cấu trúc Code Insights report

Theo Bitbucket Cloud Reports API, report thường có các trường:

| Trường | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `title` | `Security scan: SecureCheck` | Tiêu đề hiển thị. |
| `details` | `1 HIGH finding; policy failed.` | Tóm tắt hữu ích cho reviewer. |
| `report_type` | `SECURITY` | Phân loại; API cũng hỗ trợ `COVERAGE`, `TEST`, `BUG`. |
| `reporter` | `SecureCheck CI` | Công cụ hoặc integration tạo report. |
| `result` | `PASSED`, `FAILED`, `PENDING` | Trạng thái tổng hợp do integration xác định. |
| `link` | Đường dẫn HTTPS vào dashboard scanner | Cho phép xem chi tiết đã kiểm soát quyền. |
| `data` | Số HIGH finding, thời gian scan, policy pass | Các metric trình bày phía trên report. |

REST API hiện liệt kê `title`, `details` và `report_type` là trường bắt buộc. `result` và `data` nên luôn được điền trong tích hợp bảo mật có ý nghĩa. Report cho phép tối đa **10 trường dữ liệu** trong mảng `data`; các loại dữ liệu được công bố gồm `NUMBER`, `BOOLEAN`, `TEXT`, `LINK`, `PERCENTAGE`, `DURATION` và `DATE`.

### 5.1. Ví dụ JSON report bảo mật

```json
{
  "title": "SecureCheck: Security scan",
  "details": "Policy failed: one HIGH vulnerability requires review.",
  "report_type": "SECURITY",
  "reporter": "SecureCheck CI",
  "result": "FAILED",
  "data": [
    {
      "title": "High severity findings",
      "type": "NUMBER",
      "value": 1
    },
    {
      "title": "Security policy passed",
      "type": "BOOLEAN",
      "value": false
    }
  ]
}
```

Trong bài thực hành, lưu nội dung này thành `security-report.json` **trên máy hoặc workspace CI được phép thử nghiệm**; đây không phải tệp cần tạo trong dự án học liệu. Nếu có dashboard quét nội bộ, có thể thêm `link` tới một URL HTTPS chỉ cho người được ủy quyền truy cập.

**Không diễn giải sai `FAILED`:** nó thể hiện chính sách đánh giá bảo mật do integration đặt ra không đạt, không nhất thiết scanner bị crash. Ngược lại, scanner không chạy được vì lỗi hệ thống thì không được báo `PASSED`; nên ghi trạng thái phù hợp và làm CI fail để tránh “fail-open”.

## 6. Cấu trúc annotation từ kết quả quét

Một **annotation** mô tả phát hiện cụ thể. Các trường tiêu biểu:

| Trường | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `annotation_type` | Loại phát hiện, ví dụ `VULNERABILITY`, `BUG`, `CODE_SMELL`. | `VULNERABILITY` |
| `summary` | Mô tả ngắn cho người review. | `Unvalidated input reaches sensitive operation` |
| `details` | Diễn giải bổ sung, hướng khắc phục; **không chứa secret**. | `Validate the value before use.` |
| `severity` | Mức độ `CRITICAL`, `HIGH`, `MEDIUM`, `LOW`. | `HIGH` |
| `result` | `PASSED`, `FAILED`, `IGNORED` hoặc `SKIPPED`. | `FAILED` |
| `path` | Đường dẫn tệp **tương đối từ gốc repository**, không phải đường dẫn trong container runner. | `src/checkout/validate-cart.ts` |
| `line` | Số dòng trong mã được quét, nếu xác định được. | `42` |
| `external_id` | ID finding trong công cụ nguồn, ổn định cho create/update. | `securecheck-rule-104-file-42` |
| `link` | URL HTTPS tới finding chi tiết trong scanner. | Chỉ dùng URL có phân quyền. |

REST API yêu cầu ít nhất `annotation_type` và `summary` cho annotation. Với **bulk POST**, mỗi annotation cần `external_id` duy nhất để nhận diện và cập nhật. Annotation có thể không có path/line khi finding chỉ là đánh giá cấp toàn report.

### 6.1. Ví dụ JSON annotations

```json
[
  {
    "external_id": "securecheck-rule-104-checkout-42",
    "annotation_type": "VULNERABILITY",
    "summary": "Input validation is incomplete at this branch.",
    "details": "Verify the input constraints and add negative tests.",
    "severity": "HIGH",
    "result": "FAILED",
    "path": "src/checkout/validate-cart.ts",
    "line": 42
  }
]
```

Ví dụ này là finding giả định trong repository học tập, không khẳng định có lỗ hổng thật ở dòng 42. Khi dùng scanner thật, adapter phải ánh xạ chính xác đường dẫn và dòng theo commit đã quét.

### 6.2. Định vị annotation và giới hạn hiển thị

Code Insights có thể hiển thị annotation ở tệp hoặc dòng mã trong PR diff. Tuy nhiên:

- Nếu path không đúng slug hoặc đường dẫn từ gốc repository, UI có thể không gắn finding vào file như mong đợi.
- Nếu số dòng tương ứng mã cũ, file đã đổi hoặc finding nằm ngoài phần diff đang hiển thị, reviewer có thể không thấy một annotation inline dù report vẫn tồn tại.
- Trong Cloud, reviewer có thể mở **Reports** hoặc phần tổng hợp annotations ở sidebar để xem đầy đủ bối cảnh khả dụng, không chỉ những dấu trên diff.
- Khả năng xem annotation phụ thuộc chế độ hiển thị/setting của PR; người xem có thể đã ẩn annotations.

**Không lấy số annotation hiển thị inline làm tổng số lỗ hổng.** Report tổng hợp và dashboard quét gốc mới là nơi đối chiếu toàn bộ findings.

## 7. Các giới hạn API phải tính từ đầu

Theo tài liệu Bitbucket Cloud:

1. Một report có tối đa **1.000 annotations**.
2. Một lần **bulk POST** gửi tối đa **100 annotations**.
3. Mảng `data` của report có tối đa **10 phần tử**.
4. Report ID phải duy nhất trong phạm vi commit; cùng ID trên commit đó được **PUT** để cập nhật.
5. Annotation đơn lẻ có thể được tạo/cập nhật bằng **PUT** theo annotation ID; bulk annotations dùng **POST** mảng JSON có `external_id`.

Nếu scanner phát hiện hơn 100 vấn đề, adapter cần **chia thành các lô tối đa 100**. Nếu vượt giới hạn 1.000, không gửi payload vượt ngưỡng rồi coi công việc hoàn tất; hãy **tổng hợp mức độ, ưu tiên finding quan trọng** hoặc phân tách report hợp lý, đồng thời giữ link tới kết quả đầy đủ của scanner.

Các ngưỡng giới hạn này dành cho **Bitbucket Cloud** trong tài liệu tham khảo. Không áp dụng máy móc cho Bitbucket Data Center vì endpoint và cấu hình giới hạn có thể khác.

## 8. Đăng report và annotations qua REST API Bitbucket Cloud

Phần này trình bày cách gọi API từ **hệ thống quét ngoài** đã được cấp credential. Tất cả URL và tên workspace/repository trong ví dụ đều giả định; không chạy với repo production nếu chưa có quyền.

### 8.1. Điều kiện xác thực

Bạn cần:

- Tài khoản hoặc integration có **quyền truy cập repository đích**.
- Một phương thức xác thực được Cloud API hỗ trợ, chẳng hạn **API token có scopes phù hợp** hoặc OAuth access token.
- Bí mật được cấp qua secret manager/CI secret variables, không hard-code vào mã, pipeline YAML hay log.
- Kết nối TLS tới `https://api.bitbucket.org` và commit SHA thực đang được quét.

Tài liệu **Bitbucket Cloud Reports REST API** hiện công bố scope `read:repository:bitbucket` cho API token/Forge đối với các endpoint Reports/Annotations, kể cả thao tác tạo/cập nhật report; OAuth/Connect sử dụng scope `repository`. Đây là khai báo **riêng của nhóm API** và có thể gây bất ngờ vì hành động ghi report. Khi tích hợp, kiểm tra scope yêu cầu của **endpoint đang dùng**, quyền repository của danh tính và tài liệu mới nhất; đừng suy diễn scope Git Write hoặc quyền Repo Admin là bắt buộc cho mọi API ghi Code Insights.

### 8.2. Tạo hoặc cập nhật report bằng PUT

Endpoint:

```http
PUT /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}
```

Ví dụ lệnh shell chạy **trong workspace CI đã có report JSON**, nơi secret `BITBUCKET_TOKEN` được inject bảo mật:

```bash
# Các giá trị minh họa; commit phải là SHA thật đã quét
WORKSPACE=acme-eng
REPO_SLUG=checkout-api
COMMIT=replace-with-full-source-commit-sha
REPORT_ID=securecheck-sast
REPORT_URL="https://api.bitbucket.org/2.0/repositories/$WORKSPACE/$REPO_SLUG/commit/$COMMIT/reports/$REPORT_ID"

# Không bật shell tracing (set -x) khi gửi Authorization
curl --silent --show-error --fail \
  --request PUT "$REPORT_URL" \
  --header "Authorization: Bearer $BITBUCKET_TOKEN" \
  --header "Accept: application/json" \
  --header "Content-Type: application/json" \
  --data-binary @security-report.json
```

**Chú ý:** `replace-with-full-source-commit-sha` là placeholder; phải lấy SHA từ webhook/CI đúng PR và xác minh commit có trong repository đích. Nếu token trống, chưa cấp hoặc không được phép truy cập repo, lời gọi sẽ thất bại. Không lưu câu lệnh với token thật vào shell history, không bật chế độ in từng lệnh, không ghi header Authorization vào log.

`PUT` tạo report mới hoặc cập nhật report tại **cùng commit + report ID**. Hãy kiểm tra HTTP status của lời gọi thay vì chỉ nhìn stdout trống.

### 8.3. Thêm annotations bằng bulk POST

Endpoint:

```http
POST /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}/annotations
```

Sau khi report đã tồn tại, chạy:

```bash
curl --silent --show-error --fail \
  --request POST "$REPORT_URL/annotations" \
  --header "Authorization: Bearer $BITBUCKET_TOKEN" \
  --header "Accept: application/json" \
  --header "Content-Type: application/json" \
  --data-binary @security-annotations.json
```

Tệp `security-annotations.json` chứa **mảng** annotation như ví dụ ở phần 6, **tối đa 100 phần tử/lần POST**. Khi có nhiều hơn 100 findings, adapter gửi các lô tuần tự hoặc song song có giới hạn; theo dõi lỗi từng lô và chỉ coi upload thành công nếu **toàn bộ phần bắt buộc** đã được xác nhận.

Muốn cập nhật **một** annotation có ID xác định, có thể dùng:

```http
PUT /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}/annotations/{annotationId}
```

Đừng gửi annotation trước report: endpoint annotations gắn với một report đã có. Khi không có phát hiện, nên vẫn đăng **report PASSED với metric 0** (nếu scanner thực sự chạy thành công), thay vì bỏ qua report làm reviewer không biết scanner đã chạy hay chưa.

### 8.4. Kiểm tra sau khi upload

Trong một môi trường kiểm thử có quyền, dùng API đọc:

```bash
curl --silent --show-error --fail \
  --request GET "$REPORT_URL" \
  --header "Authorization: Bearer $BITBUCKET_TOKEN" \
  --header "Accept: application/json"

curl --silent --show-error --fail \
  --request GET "$REPORT_URL/annotations" \
  --header "Authorization: Bearer $BITBUCKET_TOKEN" \
  --header "Accept: application/json"
```

Kiểm tra report có `title`, `report_type: SECURITY`, `result` như dự kiến; annotation có đúng `path`, `line` và `severity`. API list có thể trả dữ liệu phân trang — nếu cần đối chiếu toàn bộ, đọc các trang tiếp theo.

## 9. Hai cách tổ chức công cụ quét: ngoài Pipelines hoặc bên trong Pipelines

### 9.1. Công cụ quét ngoài Bitbucket

Ví dụ doanh nghiệp đã dùng scanner SaaS hoặc một CI server riêng:

1. Bitbucket phát webhook PR created/source updated hoặc sự kiện commit tới hệ thống tích hợp đã xác thực.
2. Hệ thống xác minh webhook theo cấu hình bảo mật của provider, xác định đúng repository và SHA.
3. Scanner checkout đúng commit, chạy quét và sinh JSON/SARIF hoặc report riêng.
4. Adapter chuyển findings thành payload Code Insights, sau đó PUT report và POST annotations.
5. Công cụ CI công bố **commit build status** riêng nếu chính sách yêu cầu merge gate.
6. Khi branch có commit mới, integration quét lại, đăng báo cáo cho SHA mới và cập nhật build status tương ứng.

Ưu điểm: có thể dùng hệ thống bảo mật và tài khoản quản lý tập trung. Đánh đổi: phải quản trị webhook, retry, idempotency, quotas, quyền đọc source và secret dùng gọi API.

### 9.2. Chạy scanner trong Bitbucket Pipelines

Nếu đội phát triển muốn CI trong Bitbucket gọi một trình quét đã cài sẵn hoặc script nội bộ, cấu hình pipeline có thể theo ý tưởng:

```yaml
pipelines:
  pull-requests:
    "**":
      - step:
          name: Security scan and Code Insights
          script:
            - ./ci/run-security-scan.sh
            - ./ci/publish-code-insights.sh
```

**Hai script chỉ là tên minh họa**, không phải công cụ Bitbucket có sẵn. Đội tích hợp phải viết chúng, xử lý exit code scanner, chuẩn hóa JSON, upload API và thất bại CI theo policy. Nếu chạy trên runner tự quản, cần kiểm soát môi trường, quyền mạng và secrets của runner.

Tài liệu Code Insights Cloud còn mô tả **Pipelines authentication proxy** tại `localhost:29418`, cho phép gọi Reports API trong ngữ cảnh pipeline mà không phải tự thêm token trong header; pipe chạy trong container có endpoint tương ứng `host.docker.internal:29418`. Ví dụ minh họa cho pipeline step:

```bash
curl --proxy "http://localhost:29418" \
  --request PUT \
  "http://api.bitbucket.org/2.0/repositories/$BITBUCKET_REPO_OWNER/$BITBUCKET_REPO_SLUG/commit/$BITBUCKET_COMMIT/reports/securecheck-sast" \
  --header "Content-Type: application/json" \
  --data-binary @security-report.json
```

Đây là **cơ chế proxy đặc thù khi chạy trong Bitbucket Pipelines**, không phải URL để dùng ở máy cá nhân hay CI ngoài. Proxy xử lý bước xác thực theo tài liệu Atlassian; nếu không có proxy, phải dùng phương thức xác thực API chính thức qua HTTPS. Không đặt một proxy nhận credential ở mạng công khai.

### 9.3. Scanner báo lỗi: phân biệt finding và lỗi hạ tầng

| Tình huống | Code Insights | CI gate mong muốn |
| --- | --- | --- |
| Quét thành công, không có finding vi phạm policy. | `PASSED`, metric 0 hoặc mức cho phép. | Build pass nếu các kiểm tra khác cũng đạt. |
| Quét thành công, có finding CRITICAL/HIGH vi phạm policy. | `FAILED` và annotations để reviewer xử lý. | Build fail theo policy để merge checks có cơ sở chặn. |
| Scanner timeout, không tải được rule, hoặc adapter lỗi. | `PENDING` hoặc thông báo lỗi riêng, **không báo PASSED**. | Fail closed: build không được pass giả. |
| Finding đã xác minh là false positive. | Giữ dấu vết quyết định/suppression theo quy trình, cập nhật report thích hợp. | Chỉ pass nếu policy cho phép và có người chịu trách nhiệm chấp nhận. |

## 10. Làm sao kết quả hiển thị trong PR?

Theo hướng dẫn Bitbucket Cloud:

1. Mở PR liên quan; kiểm tra **source branch** và **commit mới nhất**.
2. Trong điều hướng PR, chọn **Reports** hoặc card tổng hợp Code Insights ở sidebar.
3. Chọn report có tiêu đề như `SecureCheck: Security scan` để đọc result, metric và link chi tiết.
4. Vào **Files changed** để tìm annotations hiển thị cạnh file hoặc dòng liên quan.
5. Nếu không thấy annotation inline, mở tổng hợp annotations ở phần Reports; kiểm tra tùy chọn **Show annotations** hoặc **Hide annotations** trong cài đặt diff.
6. Đối chiếu nội dung report với **SHA** đã quét và dashboard scanner gốc.

Code Insights có thể hiển thị report ở trang **Pipelines**, qua liên kết số report trong giao diện pipeline run. Nếu chưa tích hợp công cụ quét hoặc chưa gửi report qua API, mục Reports có thể trống.

### 10.1. Report và annotation khác comment của người review

Một Code Insights annotation là dữ liệu do integration tạo, không phải **bình luận review do con người viết**. Reviewer vẫn cần đánh giá mức độ nghiêm trọng, khả năng khai thác, false positive và cách sửa. Nếu cần quyết định nghiệp vụ hoặc yêu cầu tác giả bổ sung test, họ có thể để lại comment/task tại PR và liên kết tới finding.

Không nên chuyển hàng trăm findings thành hàng trăm bình luận thủ công. Code Insights giữ dữ liệu máy sinh riêng biệt, giảm nhiễu trong thảo luận giữa các thành viên.

## 11. Đưa kết quả FAILED thành điều kiện merge có hiệu lực

Trên Bitbucket Cloud, việc đăng một report có `result: FAILED` **không tự động chặn Merge**. Cần thiết kế luồng chặn phù hợp:

1. Scanner áp dụng policy được duyệt (ví dụ không có CRITICAL/HIGH mới), đưa ra kết quả **pass/fail** rõ ràng.
2. Adapter xuất **Code Insights report** để reviewer thấy chi tiết.
3. **Pipeline hoặc CI công bố build status FAILED** khi policy không đạt, cùng commit SHA.
4. Repo/project cấu hình **merge check về successful builds** hoặc điều kiện tương đương với build hiện hành.
5. Nếu cần **ngăn merge cứng**, phải kiểm tra gói Cloud có hỗ trợ cưỡng chế và bật **Prevent a merge with unresolved merge checks** (ví dụ Bitbucket Premium).
6. Đồng thời bảo vệ target branch bằng **branch restrictions** để developer không đưa mã vào `main` bằng direct push ngoài PR.

```mermaid
flowchart TD
    SC["Scanner tìm HIGH vulnerability"]
    CR["Code Insights report = FAILED<br/>annotation cho reviewer"]
    BS["CI commit build status = FAILED"]
    MC{"Build merge check<br/>được cưỡng chế?"}
    BLOCK["Không cho merge qua PR"]
    WARN["Cảnh báo nhưng có thể merge<br/>theo quyền/cấu hình"]
    SC --> CR
    SC --> BS --> MC
    MC -->|"Có"| BLOCK
    MC -->|"Chưa"| WARN
```

Các merge checks phổ biến trên Cloud có thể chỉ cảnh báo khi gói không hỗ trợ enforcement. **Không khẳng định mọi report FAILED sẽ luôn chặn merge**. Bitbucket Data Center có cơ chế **Code Insights merge checks** riêng theo phiên bản, có thể dựa vào report key/result/annotation severity; không mặc định rằng chức năng Data Center tồn tại y hệt trong Cloud.

## 12. Đảm bảo dữ liệu cập nhật và không trùng lặp

### 12.1. Quét lại khi push commit mới

Giả sử:

- Commit `C1`: scan có một finding HIGH, đăng report `FAILED` tại `C1`.
- Developer sửa mã và push commit `C2`.
- Scanner chưa chạy cho `C2`, dù report `C1` vẫn được lưu theo commit cũ.

**Không dùng kết quả `C1` để xác nhận `C2` đã an toàn.** Trigger quét phải xử lý source branch update và đăng report cho `C2`. Tương tự, merge gate phải kiểm tra build status trên commit đúng chính sách, không dùng build xanh từ một SHA trước.

### 12.2. Xử lý rerun cùng một commit

Rerun trên cùng SHA nên dùng **cùng report ID** để cập nhật. Tuy nhiên, nếu lần đầu có 10 annotations rồi lần sau chỉ còn 4, việc POST bốn annotation mới **không nhất thiết tự xóa sáu annotation cũ**. Adapter cần chiến lược đồng bộ:

- Đọc danh sách annotation hiện có rồi cập nhật/xóa đúng những ID đã biến mất; hoặc
- Xóa và tạo lại report/annotations theo quy trình được kiểm soát, tránh làm thiếu report khi upload chưa hoàn tất.

Chỉ xóa đối tượng do integration của bạn sở hữu. Đừng dọn report của scanner khác hoặc xóa dữ liệu đang cần để điều tra sự cố mà không có chính sách lưu giữ.

### 12.3. Chuẩn hóa finding để tránh sai lệch

- **Severity:** map mức độ từ scanner sang `CRITICAL/HIGH/MEDIUM/LOW` theo bảng quy đổi đã duyệt.
- **Path:** chuẩn hóa về đường dẫn tương đối gốc repository và dấu `/` phù hợp; bỏ prefix thư mục runner.
- **Line:** dùng số dòng của **phiên bản commit đã quét**, không phải source mapping của bản build khác nếu không tương ứng.
- **External ID:** tạo khóa ổn định để rerun không sinh bản ghi trùng lặp.
- **Details:** chỉ giữ mô tả cần thiết và hướng sửa; không gửi credential hoặc dữ liệu cá nhân bị phát hiện.
- **Result:** tách scanner chạy thành công/không thành công với policy pass/fail.
- **Link:** dẫn tới dashboard có kiểm soát quyền; không nhúng URL chứa token trong query string.

## 13. Quyền truy cập và bảo mật của integration

### 13.1. Nguyên tắc ít đặc quyền nhất

| Thành phần | Quyền cần đánh giá | Lưu ý |
| --- | --- | --- |
| Scanner tải mã | Read đối với repository được quét. | Không cấp Admin chỉ để quét. |
| Adapter đăng Code Insights | Quyền/scopes Reports API Cloud theo tài liệu endpoint và danh tính có quyền repo. | Không suy từ Git push permission sang reports permission. |
| CI công bố build status | Scope tương ứng với API build status hoặc cơ chế của CI. | Tách credential nếu chính sách tổ chức yêu cầu. |
| Reviewer đọc report | Quyền đọc PR/repository và có quyền tới dashboard scanner nếu click link. | Jira permission không thay thế Bitbucket repo permission. |
| Runner chạy scanner | Quyền thực thi, truy cập artifact, secret, mạng theo nhiệm vụ. | Không để mã PR không tin cậy đọc secrets của bước privileged. |

Với scanner bên thứ ba, cần kiểm tra **loại dữ liệu rời khỏi hệ thống**: mã nguồn, dependency manifest, đường dẫn tệp, log, checksum, dữ liệu cá nhân hoặc bí mật. Thực hiện đánh giá provider và yêu cầu lưu trữ dữ liệu theo quy định doanh nghiệp.

### 13.2. Xử lý finding liên quan secret

Nếu scanner phát hiện secret:

1. **Không sao chép nguyên secret** vào report, annotation, chat, task hoặc issue.
2. Báo cáo loại, tệp/dòng và fingerprint đã che/mã định danh không thể dùng để xác thực.
3. Thu hồi/rotate secret theo quy trình, vì xóa khỏi HEAD chưa xóa các bản sao trong lịch sử Git.
4. Xác định tác động, quyền và hệ thống đã sử dụng secret; phối hợp nhóm bảo mật.
5. Tránh đưa hướng dẫn khai thác hoặc thông tin nhạy cảm lên PR đông người đọc; dùng kênh xử lý sự cố được ủy quyền.

### 13.3. Không chặn nhầm hoặc bỏ sót quá mức

Ngưỡng HIGH/CRITICAL không phải luật bất biến cho mọi sản phẩm. Một finding false positive có thể cần miễn trừ với lý do, người phê duyệt, hạn sử dụng và kiểm chứng lại; một finding MEDIUM trong hệ thống thanh toán có thể nghiêm trọng tùy khả năng khai thác. Policy cần xét **mức độ, khả năng khai thác, dữ liệu bị ảnh hưởng và môi trường thực tế**, không chỉ đếm findings.

## 14. Thực hành: tích hợp SecureCheck vào PR checkout-api

### 14.1. Bối cảnh

Workspace giả định `acme-eng` có repository `checkout-api` và PR **#42** từ `feature/SEC-42-hardening` tới `main`. Scanner ngoài `SecureCheck` phân tích commit `C1` và phát hiện:

| Finding | Severity | Vị trí | Kết quả đánh giá |
| --- | --- | --- | --- |
| `SEC-104`: kiểm tra đầu vào chưa đầy đủ | HIGH | `src/checkout/validate-cart.ts:42` | Cần xem lại và bổ sung test. |
| `DEP-007`: dependency có advisory | MEDIUM | `package-lock.json` | Cần cập nhật phiên bản hoặc ghi quyết định. |

Giả sử policy nhóm chặn HIGH/CRITICAL. Report của `C1` nên là **FAILED**. Với finding dependency không chỉ ra dòng cụ thể, có thể giữ ở report hoặc tạo file-level annotation nếu công cụ có metadata đáng tin; không bịa số dòng.

### 14.2. Các bước thực hành

1. Xác nhận repository/PR đúng và lấy **full SHA** của source branch.
2. Chạy scanner trên snapshot tương ứng; giữ file kết quả ở vùng artifact CI bảo mật.
3. Chuẩn hóa `SEC-104` sang annotation có `annotation_type: VULNERABILITY`, `severity: HIGH` và đường dẫn/dòng đúng.
4. Tạo report JSON có `report_type: SECURITY`, `result: FAILED`, `data` chứa số HIGH và kết quả policy.
5. Gọi **PUT report** trên đúng commit SHA và **POST annotations** sau đó.
6. Kiểm tra bằng **GET report/annotations** và bằng **PR → Reports / Files changed**.
7. Đưa kết quả policy vào build status; xác minh merge checks của nhánh đích theo gói đang sử dụng.
8. Tác giả sửa lỗi và push commit `C2`; scanner chạy lại, tạo report mới **trên `C2`** với `PASSED` nếu không còn vi phạm.
9. Reviewer đối chiếu commit mới nhất, trạng thái CI, số finding và quyết định merge.

### 14.3. Bảng bằng chứng cần ghi

| Câu hỏi | Giá trị cần điền khi thực hành |
| --- | --- |
| Repository và PR nào? | Workspace, repo slug, PR ID. |
| Đã quét commit nào? | Full SHA và thời gian scan. |
| Scanner/rule set gì? | Công cụ, phiên bản rule, loại SAST/SCA. |
| Report ID? | Ví dụ `securecheck-sast`; không trùng công cụ khác. |
| Report result? | `FAILED` cho `C1`, `PASSED` cho `C2` nếu thực tế đạt. |
| Annotation severity/path/line? | Mức độ và vị trí từ scanner; không bịa. |
| Upload API thành công? | HTTP status, GET xác minh ID và dữ liệu. |
| Reviewer thấy gì? | Report trong PR, annotation trên diff nếu phù hợp. |
| Đã chặn merge thật chưa? | Build status, merge checks, gói và enforcement. |
| Cách giải quyết finding? | Commit sửa, test, ticket/suppression có phê duyệt. |

**Tiêu chí đạt:** Người học giải thích được vì sao report FAILED **không tự chặn merge**, trình bày đúng mối liên hệ report–commit–PR, upload được report/annotation trong môi trường thử nghiệm có quyền, rồi chứng minh report đã cập nhật cho commit mới thay vì giữ kết quả cũ.

## 15. Khắc phục lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| **401 Unauthorized** | Token hết hạn, sai kiểu xác thực, không gửi header. | Kiểm tra token, phương thức Bearer/OAuth và CI secret injection; không in token để debug. |
| **403 Forbidden** | Danh tính không có repo access hoặc scope không phù hợp. | Kiểm tra quyền repo và scopes endpoint trong tài liệu REST Cloud. |
| **404 Not Found** | Sai workspace/repo slug/commit/reportId, thiếu quyền private repo. | Soát URL, repo, SHA và access; tránh tự suy ra đối tượng thật sự không tồn tại. |
| **400 Bad Request** | Payload sai `report_type`, `annotation_type`, severity, data hoặc thiếu field. | Đối chiếu schema API, xem body lỗi đã lọc dữ liệu nhạy cảm. |
| Report đã upload nhưng không thấy trong PR | Report gắn với SHA khác, PR đã có commit mới, hoặc UI chưa hiển thị/refresh. | Xác minh source SHA, GET report và mở đúng PR/commit. |
| Có report nhưng không thấy dấu ở dòng mã | Finding ngoài diff, đường dẫn/dòng sai, annotations đang bị ẩn. | Xem PR Reports và settings hiển thị; kiểm tra path/line tại commit. |
| POST annotations lỗi khi có nhiều phát hiện | Quá 100/lô, quá 1.000/report hoặc dữ liệu không hợp lệ. | Chia batch, tổng hợp/ưu tiên findings, đối chiếu trạng thái từng lô. |
| Rerun khiến finding cũ vẫn tồn tại | Upsert annotation mới nhưng không xóa ID đã biến mất. | Đồng bộ danh sách annotation theo `external_id` hoặc xóa/recreate report theo quy trình. |
| Scanner fail nhưng report hiển thị PASSED | Adapter coi exit code khác 0 là không có finding, hoặc nuốt lỗi. | Thiết kế fail closed và phân biệt lỗi scan với policy fail. |
| `FAILED` nhưng PR vẫn merge được | Code Insights không tự là merge check; build status/check chưa enforce. | Kết hợp CI gate, successful-build merge checks, Premium enforcement và branch restrictions. |
| Link scanner không mở được | URL nội bộ hoặc quyền dashboard khác Bitbucket. | Cấp quyền phù hợp, kiểm tra URL không chứa token. |
| Pipeline đã quét nhưng không có report | Script upload không chạy hoặc bỏ qua HTTP lỗi. | Kiểm tra log/exit code của bước upload, GET report và điều kiện trigger. |

### 15.1. Quy trình điều tra từng lớp

Khi thiếu finding trong PR, nên điều tra theo thứ tự:

1. **Scanner:** thực sự chạy, hoàn thành và sinh dữ liệu?
2. **Normalizer:** có tạo report JSON và annotations JSON hợp lệ?
3. **Commit:** SHA quét có đúng source branch của PR?
4. **API:** có nhận report trước annotation; HTTP status có thành công?
5. **Repository:** đúng workspace và slug, danh tính có quyền?
6. **UI:** report gắn với SHA mới nhất, annotations không bị ẩn, diff đúng?
7. **Policy:** build status và merge checks có phản ánh policy thất bại?

Không chỉnh branch permissions hoặc cấp Repository Admin trước khi biết lỗi thuộc lớp nào.

## 16. Checklist đưa scanner vào vận hành

- [ ] Scanner được phép xử lý source và dependency dữ liệu của repository.
- [ ] Quy trình trigger xử lý PR mới và mỗi lần source branch cập nhật.
- [ ] Scanner quét đúng full source commit SHA, không trộn merge commit/target.
- [ ] Tên report ID và external annotation IDs ổn định, không xung đột.
- [ ] JSON report có `SECURITY`, `result`, số finding và policy rõ ràng.
- [ ] Annotation có path tương đối, line hợp lệ và severity được chuẩn hóa.
- [ ] Report được PUT **trước** annotation, batch tối đa 100, tổng tối đa 1.000/report.
- [ ] API token/scopes đúng endpoint; credential chỉ ở CI secret store.
- [ ] Scanner error/timeout không bị công bố thành `PASSED`.
- [ ] Rerun đồng bộ findings cũ và mới, tránh annotation tồn đọng.
- [ ] Report và annotations hiển thị được trong PR có quyền, dashboard link không lộ dữ liệu.
- [ ] Chính sách merge sử dụng build status/check và branch restrictions; không dựa vào `FAILED` report đơn lẻ.
- [ ] Có quy trình triage, false positive, risk acceptance và thu hồi secret nếu bị lộ.
- [ ] Ghi nhận SHA, scanner version, report ID, build ID và thời điểm kiểm chứng phục vụ truy vết.

## 17. Câu hỏi tự kiểm tra

**Câu 1.** Code Insights có tự quét mã để phát hiện lỗ hổng không?  
**Đáp án:** Không. Scanner hoặc integration bên ngoài cung cấp kết quả; Code Insights hiển thị reports và annotations trong Bitbucket.

**Câu 2.** Report và annotation khác nhau thế nào?  
**Đáp án:** Report là tổng quan ở cấp commit; annotation mô tả finding cụ thể, có thể gắn tệp/dòng và phải thuộc một report.

**Câu 3.** URL Reports REST API Cloud gắn report với PR ID hay commit SHA?  
**Đáp án:** Với **commit SHA**. Cần quét và upload lại khi source branch có commit mới.

**Câu 4.** Nếu dùng một công cụ quét lại cùng SHA, nên đổi report ID mỗi lần không?  
**Đáp án:** Thường không. Dùng một ID ổn định để PUT cập nhật và quản lý annotations bằng external IDs; tránh tạo bản ghi trùng.

**Câu 5.** Gửi 350 annotations qua một bulk POST có hợp lệ không?  
**Đáp án:** Không. Cloud hỗ trợ tối đa **100 annotations mỗi POST**, report có tối đa **1.000**; phải chia lô.

**Câu 6.** Report security có `result: FAILED` nhưng reviewer vẫn thấy nút Merge. Có chắc là bug không?  
**Đáp án:** Không. FAILED Code Insights không mặc nhiên chặn merge; cần CI build status, merge check và cơ chế enforce phù hợp.

**Câu 7.** Một finding có path `/opt/runner/build/src/app.ts` và line 20. Có nên gửi nguyên path đó không?  
**Đáp án:** Không. `path` cần là đường dẫn tệp tương đối từ gốc Git repository tại commit được quét, ví dụ `src/app.ts`.

**Câu 8.** Tại sao annotation hợp lệ có thể không xuất hiện cạnh dòng diff?  
**Đáp án:** Dòng không nằm trong phần diff được hiển thị, số dòng/path không khớp, hoặc người xem đã ẩn annotations; kiểm tra phần Reports tổng hợp.

**Câu 9.** Scanner không kết nối được kho dữ liệu lỗ hổng, nhưng không tìm thấy finding. Có nên gửi report PASSED không?  
**Đáp án:** Không. Quét chưa hoàn thành đáng tin cậy; ghi trạng thái lỗi/phù hợp và chặn CI theo nguyên tắc fail closed.

**Câu 10.** Nếu công cụ tìm thấy một API key trong repository, có nên viết đầy đủ key vào annotation để reviewer kiểm chứng không?  
**Đáp án:** Không. Phải che dữ liệu nhạy cảm, thu hồi/rotate key và xử lý trong kênh bảo mật được phê duyệt.

**Câu 11.** Có thể dùng nguyên endpoint Cloud Reports API cho Bitbucket Data Center không?  
**Đáp án:** Không. Data Center có REST Code Insights, payload và merge checks riêng; phải theo tài liệu đúng sản phẩm/phiên bản.

**Câu 12.** Report của `C1` PASSED, nhưng developer push `C2`. Có thể merge vì `C1` đã qua quét không?  
**Đáp án:** Chưa. Cần quét và công bố kết quả, build status cho commit phù hợp mới nhất theo chính sách.

## 18. Ghi nhớ

Đưa kết quả quét bảo mật vào Bitbucket PR là chuỗi **scanner → finding chuẩn hóa → report SECURITY tại đúng commit → annotations VULNERABILITY → PR Reports/diff → reviewer và policy gate**. Report cho bức tranh tổng quan, annotation giúp tìm chính xác vấn đề, còn **CI/build status + merge checks + branch restrictions** mới là các lớp cần phối hợp để ngăn thay đổi không đạt yêu cầu. Luôn gắn kết quả với SHA mới nhất, bảo vệ token/secret, giải quyết false positive có kiểm soát và phân biệt rõ Bitbucket Cloud với Data Center.

### Tài liệu tham khảo chính thức

- [Atlassian — Code insights (Bitbucket Cloud)](https://support.atlassian.com/bitbucket-cloud/docs/code-insights/): khái niệm reports/annotations, giao diện PR và Pipelines, REST API, proxy xác thực, giới hạn dữ liệu.
- [Atlassian — Bitbucket Cloud REST API: Reports](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-reports/): PUT report, POST/PUT annotations, schema, scopes, kết quả và giới hạn batch.
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): successful-build merge checks, cảnh báo và yêu cầu Premium khi cưỡng chế.
- [Atlassian — Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/): bảo vệ nhánh đích khỏi direct push ngoài quy trình PR.
- [Atlassian — How to add code insights to pull requests (Data Center)](https://developer.atlassian.com/server/bitbucket/how-tos/code-insights/): mô hình Data Center, khác biệt REST API, annotations và tác động tới merge.
- [Atlassian — Bitbucket Data Center REST API: Insights](https://developer.atlassian.com/server/bitbucket/rest/v810/api-group-builds-and-deployments/): endpoint/payload Code Insights của Data Center, không dùng thay Cloud.
