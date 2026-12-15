# Cấp quyền tối thiểu cho bot, CI và tích hợp

Khi nhóm phát triển dùng Bitbucket, không phải mọi hoạt động Git đều do con người trực tiếp thực hiện. Hệ thống **CI** cần lấy mã và chạy kiểm thử; **bot** có thể cập nhật trạng thái hoặc mở pull request (PR); **runner** thực thi bước build/deploy; **webhook** chuyển sự kiện đến dịch vụ khác; công cụ phát hành có thể cần ghi tag hoặc triển khai phiên bản. Nếu dùng một tài khoản quản trị workspace và chia sẻ credential cho tất cả những thành phần này, chỉ một tác vụ bị xâm nhập cũng có thể gây ảnh hưởng tới nhiều repository.

Bài học thuộc chương **Phân quyền** của mô-đun **`COLLABORATION_BITBUCKET`**. Mục tiêu là áp dụng nguyên tắc **quyền tối thiểu (least privilege)** khi tổ chức cộng tác qua workspace, repository Git, branch, PR, code review, merge checks, Bitbucket Pipelines, webhook và runner; đồng thời giữ khả năng quản lý thay đổi mã và phát hành theo nhóm.

> **Phạm vi sản phẩm:** Các ví dụ tập trung vào **Bitbucket Cloud**. Tên quyền, scope của token, vị trí cài đặt và khả năng giới hạn deployment có thể khác theo gói dịch vụ hoặc thay đổi theo phiên bản. Bitbucket Data Center có cơ chế token, quyền và runner khác; không áp dụng nguyên xi hướng dẫn Cloud. Khi cấp quyền thực tế, phải đối chiếu giao diện và tài liệu Atlassian đang có hiệu lực.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **bot**, **CI job**, **runner**, **webhook receiver** và **dịch vụ tích hợp** theo nhiệm vụ và bề mặt truy cập.
2. Chọn credential phù hợp: SSH access key chỉ đọc, access token cấp repository/project/workspace, API token theo người dùng, OAuth hoặc secret webhook.
3. Xây ma trận quyền theo **danh tính – tài nguyên – thao tác – môi trường – thời hạn** thay vì cấp admin theo thói quen.
4. Cấu hình pipeline để tác vụ kiểm thử không nhận secret triển khai và môi trường production chỉ cho phép thao tác được ủy quyền.
5. Thực hiện quy trình kiểm thử quyền được phép và bị từ chối, luân chuyển credential và xử lý sự cố rò rỉ.

## 2. Quyền tối thiểu là gì?

**Quyền tối thiểu** nghĩa là một định danh chỉ được làm đúng những việc cần thiết trên những tài nguyên cần thiết, trong thời gian cần thiết. Với automation, không đủ chỉ hỏi “bot có đăng nhập được không?”; cần hỏi thêm “bot có thể làm gì sau khi đã đăng nhập?”.

Năm chiều cần xác định trước khi cấp quyền:

| Chiều | Câu hỏi | Ví dụ an toàn |
| --- | --- | --- |
| **Danh tính** | Ai hoặc công việc nào đang thực hiện? | `ci-read-payments-api` riêng cho job kiểm thử. |
| **Tài nguyên** | Truy cập repository, project, workspace hay môi trường nào? | Chỉ `payments-api`, không phải toàn workspace `acme-engineering`. |
| **Thao tác** | Chỉ đọc, đẩy branch, tạo PR, ghi trạng thái build, triển khai hay quản trị? | Job kiểm thử chỉ clone/fetch và đọc dependency cần thiết. |
| **Ngữ cảnh/môi trường** | Chạy ở pull request, nhánh `main`, staging hay production? | Secret production chỉ cấp cho bước deployment production được kiểm soát. |
| **Thời hạn** | Quyền tồn tại bao lâu, ai thu hồi và xoay vòng? | Token có ngày hết hạn, owner và lịch luân chuyển. |

**Ví dụ:** Một job chỉ chạy `npm test` trên `payments-api` cần đọc mã nguồn. Nó không cần quyền push, tạo tag, merge PR, sửa branch restrictions, đọc biến production hoặc quản trị workspace.

### 2.1. Các nhóm định danh tự động

| Thành phần | Nhiệm vụ thường gặp | Ranh giới cần bảo vệ |
| --- | --- | --- |
| **Bot** | Tạo PR cập nhật dependency, gắn nhãn, comment hoặc cập nhật báo cáo. | Không cấp khả năng merge/chỉnh chính sách nếu nhiệm vụ chỉ tạo đề xuất. |
| **CI job** | Checkout mã, build, test, quét dependency, tạo artifact. | Không phát credential triển khai cho job chạy mã chưa tin cậy. |
| **Runner** | Máy/container thực thi step trong Pipelines. | Quyền hệ điều hành, mạng, lưu trữ và credential của runner khác với quyền Git của một bước. |
| **Webhook receiver** | Nhận sự kiện push/PR/build rồi gửi thông báo hoặc kích hoạt xử lý. | Xác minh nguồn sự kiện; không cần quyền ghi Git chỉ để nhận webhook. |
| **Deployment integration** | Đưa artifact đã kiểm chứng tới staging/production. | Phân biệt quyền tạo artifact với quyền triển khai và quyền thay đổi hạ tầng. |

Mỗi thành phần có thể có **nhiều tầng quyền**: quyền trong Bitbucket, quyền ở môi trường thực thi và quyền trên dịch vụ bên ngoài. Giới hạn một tầng không tự động giới hạn các tầng còn lại.

## 3. Chọn đúng credential trong Bitbucket Cloud

### 3.1. Các lựa chọn phổ biến

| Cơ chế | Phạm vi/đặc điểm | Khi nên dùng | Điều cần tránh |
| --- | --- | --- | --- |
| **Repository SSH access key** | Khóa SSH **chỉ đọc** repository được thêm khóa. | Máy build chỉ cần `git clone`/`fetch` một repository. | Không coi access key này là khóa có quyền push hoặc cấp rộng tùy ý. |
| **Project SSH access key** | Khóa SSH **chỉ đọc** các repository thuộc project; độ rộng lớn hơn repo key. | Công cụ cần đọc nhiều repository trong cùng project. | Không dùng cho một kho đơn lẻ nếu repo key đã đủ. |
| **Repository access token** | Token gắn với **một repository**, có các quyền/scope được chọn lúc tạo. | Bot hoặc công cụ dùng API/Git trên đúng một kho. | Cấp scope ghi/admin khi job chỉ đọc; tái sử dụng token cho nhiều công việc. |
| **Project / workspace access token** | Token gắn với project hoặc workspace, phạm vi rộng hơn; khả dụng theo gói và chính sách. | Dịch vụ thật sự cần thao tác trên nhiều kho trong ranh giới đã duyệt. | Dùng token workspace cho một job chỉ làm việc trên một repository. |
| **API token của tài khoản** | Token gắn với **một Atlassian/Bitbucket account**, chọn scope và có thể có giới hạn workspace. | Tích hợp cần hành động trong ngữ cảnh người dùng và được tổ chức phê duyệt. | Dùng token cá nhân của nhân viên làm credential dùng chung lâu dài. |
| **OAuth cho ứng dụng** | Ủy quyền qua luồng ứng dụng/người dùng, tùy mô hình và quyền được cấp. | Tích hợp phục vụ nhiều người dùng cần cơ chế cấp/thu hồi quyền có kiểm soát. | Xin quyền quá rộng hoặc tự lưu token trong mã nguồn. |
| **Webhook secret** | Bí mật dùng để kiểm tra chữ ký thông điệp webhook. | Dịch vụ nhận webhook cần xác minh sự kiện đến từ Bitbucket. | Nhầm webhook secret với token cho phép gọi API hoặc push Git. |

Atlassian phân biệt **access token gắn với tài nguyên** và **API token gắn với người dùng**. Access token có phạm vi repository/project/workspace và không tự cấp quyền ngoài tài nguyên đó; token có thể hết hạn và được thu hồi, nhưng không thể xem lại hoặc sửa giá trị sau khi tạo. Một số loại token hoặc khả năng quản lý theo cấp project/workspace phụ thuộc gói Bitbucket Cloud. Không suy ra cùng một danh sách scope có thể dùng cho tất cả loại token.

> **Phân biệt thuật ngữ:** *Repository/project access key* là khóa **SSH chỉ đọc** dùng cho Git; *repository/project/workspace access token* là credential có thể chọn scope phù hợp. Tên gọi gần giống không có nghĩa khả năng tương đương.

### 3.2. Scope cần đúng với API và nhiệm vụ

Đừng chọn tất cả quyền chỉ để một endpoint API trả về thành công. Trước tiên xem tác vụ dùng **API nào** hoặc **Git operation nào**. Ví dụ với **API token theo tài khoản** trong Bitbucket Cloud, tài liệu Atlassian nêu scope `read:repository:bitbucket` để clone và thêm `write:repository:bitbucket` khi cần push. Đây là ví dụ scope của **loại API token này**; scope của access token gắn repository có thể được trình bày theo cách khác.

Quyết định cấp quyền theo thao tác:

- **Xem commit hoặc clone:** yêu cầu quyền đọc đối với repository cụ thể.
- **Đẩy branch cập nhật tự động:** chỉ thêm quyền ghi khi thực sự cần; bảo vệ `main` bằng branch restrictions và tạo PR để được review.
- **Gọi API PR/comment/build status:** chỉ cấp scope tương ứng với API đang gọi; nhiều API có quyền riêng, cần tra cứu trước khi tạo token.
- **Tạo tag phát hành:** xác minh quyền ghi và các giới hạn đối với tag/branch; tách khỏi job kiểm thử.
- **Triển khai production:** quyền Git không tự cấp quyền cloud/Kubernetes; dùng định danh triển khai riêng và giới hạn tài nguyên đích.
- **Sửa repository settings / quyền thành viên:** là nhiệm vụ quản trị; không đưa vào token CI trừ khi có yêu cầu và phê duyệt cụ thể.

Nếu một API yêu cầu scope bổ sung, hãy ghi rõ endpoint, lý do cần quyền, người duyệt và tác động khi token bị lộ. Cân nhắc tách job thay vì nới quyền của token chung.

## 4. Ma trận quyền mẫu cho sản phẩm Payments

Giả sử workspace `acme-engineering` chứa project `PAY` với các repository `payments-api`, `payments-web` và `payments-infra`.

| Định danh tự động | Công việc | Tài nguyên và quyền tối thiểu | Quyền không cần |
| --- | --- | --- | --- |
| `ci-test-api` | Checkout `payments-api`, chạy unit/integration test. | Read một repository; có thể dùng repository SSH access key. | Write, merge, admin, production secret. |
| `dependabot-pay` *(tên bot minh họa)* | Cập nhật dependency và tạo PR vào `payments-api`. | Read/write repository và các quyền API tạo PR thực sự cần. | Workspace admin, push trực tiếp `main`, quyền deploy. |
| `build-reporter` | Đọc kết quả build và gửi trạng thái vào PR. | API scope chỉ đủ đọc/ghi trạng thái theo tài liệu endpoint. | Sửa mã hoặc quyền repository nếu chỉ ghi trạng thái. |
| `release-tag-job` | Tạo tag bản phát hành đã được phê duyệt. | Quyền ghi cần cho thao tác tag ở repository, trong pipeline được kiểm soát. | Quyền quản trị workspace hoặc môi trường không liên quan. |
| `deploy-staging` | Triển khai artifact sang staging. | Quyền hệ thống deploy staging, credential của môi trường staging. | Credential production. |
| `deploy-production` | Triển khai artifact được duyệt lên production. | Credential production riêng, phạm vi dịch vụ đích cần thiết. | Quyền sửa hạ tầng khác hoặc xóa tài nguyên ngoài phạm vi. |
| `pr-webhook-receiver` | Nhận sự kiện PR merged, gửi thông báo. | Secret xác minh webhook và quyền gửi thông báo ở đích. | Token Git để push hoặc token quản trị Bitbucket. |

Tên và cách phân công trên là chính sách minh họa. Bitbucket có thể dùng identity và cơ chế token khác tùy tích hợp. **Không buộc mọi hàng phải có một tài khoản Bitbucket riêng** nếu nền tảng cho phép dùng access key/token gắn đúng tài nguyên. Điều quan trọng là tách credential và phạm vi để một job không dễ dàng sử dụng quyền của job khác.

## 5. Cấp quyền cho bot an toàn

Một bot cập nhật dependency tạo ra thay đổi mã, nên về mặt rủi ro nó tương tự một tác giả PR. Vì vậy, dù bot được tin cậy, thay đổi của nó vẫn cần CI và review.

### 5.1. Quy trình thiết lập bot

1. **Ghi nhiệm vụ:** bot mở PR cập nhật dependency trên `payments-api`, không merge hoặc triển khai.
2. **Xác định API và thao tác Git:** bot cần clone, push branch riêng và tạo PR qua API.
3. **Chọn định danh:** ưu tiên repository access token nếu phù hợp với luồng và có scope cần thiết; nếu ứng dụng cần OAuth hoặc API token theo người dùng, tuân thủ chính sách xác thực của tổ chức.
4. **Chọn scope tối thiểu:** chỉ kho và thao tác bot thực sự dùng, không cấp `admin` để tránh lỗi quyền trong giai đoạn thử nghiệm.
5. **Bảo vệ nhánh:** bot tạo `automation/deps-<id>` rồi PR về `main`; cấu hình branch restrictions/merge checks để bot không bỏ qua review.
6. **Lưu credential an toàn:** secret store hoặc biến secured phù hợp, phân quyền cho job được phép.
7. **Thử nghiệm:** bot phải tạo được branch và PR, đồng thời **không** sửa repository settings hoặc merge vào nhánh bảo vệ trái chính sách.
8. **Ghi owner, hạn dùng và thu hồi:** mô tả ai quản lý token, hệ thống nào sử dụng và điều kiện vô hiệu hóa.

Tên branch trong bước 5 là quy ước ví dụ của nhóm; cần bảo đảm việc tạo và merge PR theo đúng chính sách thực tế.

### 5.2. Những lỗi triển khai bot thường gặp

- Dùng **token cá nhân của quản trị viên** cho mọi bot: khó thu hồi khi nhân viên thay đổi; phạm vi rộng và quyền ngoài nhiệm vụ.
- Dùng **một token cho build, release, deploy**: rò rỉ trong job test có thể tạo đường đi tới production.
- Cho bot **push trực tiếp `main`**: bỏ qua cơ hội review các thay đổi tự động.
- Gắn secret vào URL Git hoặc lệnh có thể xuất hiện trong log: có thể lộ qua lịch sử shell, log, trace hoặc cấu hình remote.
- Cấp workspace token “cho tiện”: làm tăng thiệt hại tiềm năng từ một kho hoặc một integration bị xâm nhập.

## 6. Phân tách quyền giữa các giai đoạn Bitbucket Pipelines

Pipeline thường bao gồm các step có mức tin cậy khác nhau. Chẳng hạn, step kiểm thử chạy trên code của PR có thể thực thi script được tác giả PR thay đổi. Do đó không nên cấp trực tiếp secret triển khai production cho step này, kể cả khi token được đánh dấu **secured**.

### 6.1. Ba mức biến Pipelines cần phân biệt

| Loại cấu hình | Phạm vi sử dụng điển hình | Lưu ý phân quyền |
| --- | --- | --- |
| **Workspace variables** | Giá trị dùng chung cho nhiều repository trong workspace. | Không lưu production secret toàn workspace chỉ vì dễ cấu hình; phạm vi có thể rộng hơn nhu cầu. |
| **Repository variables** | Biến dùng cho build của một repository. | Chỉ sử dụng cho thông tin cần ở phạm vi repository; quản lý bởi người được cấp quyền phù hợp. |
| **Deployment variables** | Biến riêng theo môi trường như `staging` hoặc `production`. | Phù hợp để tách credential môi trường; kết hợp với kiểm soát quyền deploy và branch. |

Bitbucket Pipelines hỗ trợ đánh dấu biến nhạy cảm là **secured** để hạn chế hiển thị và che giá trị trong log. Đây là biện pháp hỗ trợ, **không phải ranh giới an toàn tuyệt đối**: code có quyền dùng biến vẫn có thể cố tình gửi giá trị ra ngoài. Vì vậy, người được phép thay đổi pipeline và trigger job có secret cần được kiểm soát.

### 6.2. Ví dụ pipeline tách test và deploy

```yaml
# Ví dụ minh họa; thay script bằng các lệnh có thật của dự án.
image: node:20

pipelines:
  pull-requests:
    '**':
      - step:
          name: Test PR without deployment credentials
          script:
            - npm ci
            - npm test

  branches:
    main:
      - step:
          name: Build
          script:
            - npm ci
            - npm run build
      - step:
          name: Deploy staging
          deployment: staging
          trigger: manual
          script:
            - ./scripts/deploy-staging.sh
      - step:
          name: Deploy production
          deployment: production
          trigger: manual
          script:
            - ./scripts/deploy-production.sh
```

Trong ví dụ, bước PR chỉ kiểm thử. Các bước deploy sử dụng **deployment variables** của môi trường tương ứng, được cấu hình trong Repository settings → Pipelines → Deployments và chỉ tồn tại khi tổ chức đã cấu hình đúng. `trigger: manual` giúp bổ sung bước kích hoạt thủ công nhưng **không tự tạo ra cơ chế phê duyệt an toàn**; phải kiểm tra quyền chạy pipeline, giới hạn branch, quyền deployment và khả năng cưỡng chế theo gói Bitbucket Cloud. Một số **custom deployment permissions** yêu cầu gói Premium.

Không đặt token, private key hoặc mật khẩu trực tiếp trong `bitbucket-pipelines.yml`. Khi cần một giá trị, sử dụng secret của đúng repository hoặc môi trường và hạn chế quyền hệ thống nơi job sẽ sử dụng nó. Những giá trị công khai như tên môi trường hoặc đường dẫn artifact không nhất thiết là secret.

### 6.3. Ranh giới của runner

Runner tự quản thường có quyền truy cập mạng nội bộ, Docker daemon, ổ đĩa hoặc cloud metadata tùy cách triển khai. Quyền trong Bitbucket chỉ là một phần của mô hình bảo mật. Người quản trị cần:

- Chạy runner bằng tài khoản hệ điều hành có quyền tối thiểu; giới hạn Docker socket, đặc quyền và filesystem được mount.
- Không dùng runner chứa credential production cho job PR không tin cậy nếu không có cơ chế cô lập thích hợp.
- Tách runner hoặc môi trường theo mức nhạy cảm khi cần; tránh lưu secret lâu dài trên máy build dùng chung.
- Hạn chế outbound network và quyền truy cập hạ tầng bên ngoài; chỉ cho phép endpoint job thực sự cần.
- Cập nhật runner/image, theo dõi log, loại bỏ dữ liệu tạm và vô hiệu hóa runner không còn sử dụng.
- Quản lý credential đăng ký runner riêng với token Git và credential triển khai.

Một runner có thể đủ quyền clone repository nhưng vẫn không cần quyền triển khai production. Đừng vì step chạy trên runner của nhóm vận hành mà mặc nhiên coi mọi code chạy trong step là đáng tin.

## 7. Webhook: xác minh sự kiện trước khi kích hoạt hành động

Webhook gửi sự kiện như push, PR created, PR merged hoặc build status đến dịch vụ nhận. **Nhận webhook không đòi hỏi bot có quyền ghi repository.** Thứ mà dịch vụ nhận cần trước tiên là cơ chế kiểm tra thông điệp đến từ bên gửi mà mình tin cậy.

Bitbucket Cloud hỗ trợ **webhook secret** và chữ ký HMAC trong header `X-Hub-Signature`. Theo tài liệu hiện tại, dạng thường gặp là `sha256=<hex-digest>`. Dịch vụ nhận nên:

1. Dùng HTTPS và lưu webhook secret trong secret manager của phía nhận.
2. Nhận **raw request body** để tính HMAC; không định dạng lại JSON trước khi tính chữ ký.
3. Đọc header `X-Hub-Signature`, kiểm tra thuật toán và so sánh HMAC bằng phép so sánh có thời gian ít phụ thuộc dữ liệu.
4. Chỉ xử lý **những event đã allowlist**, kiểm tra repository/workspace mong đợi trong payload.
5. Đảm bảo xử lý lặp (idempotency), giới hạn tần suất và ghi log không chứa secret.
6. Với webhook có thể kích hoạt phát hành, áp dụng **kiểm soát ủy quyền bổ sung** trước khi triển khai; chữ ký chỉ xác minh thông điệp, không tự tạo quyền release.

Ví dụ hàm kiểm tra chữ ký bằng Node.js (thích hợp để tích hợp vào handler đã nhận raw body):

```javascript
import { createHmac, timingSafeEqual } from 'node:crypto';

export function verifyBitbucketWebhook(rawBody, signatureHeader, webhookSecret) {
  if (!Buffer.isBuffer(rawBody) ||
      typeof signatureHeader !== 'string' ||
      typeof webhookSecret !== 'string') return false;

  // Chỉ chấp nhận sha256; xử lý phiên bản thuật toán khác theo chính sách.
  if (!/^sha256=[a-f0-9]{64}$/i.test(signatureHeader)) return false;

  const expected = 'sha256=' +
    createHmac('sha256', webhookSecret).update(rawBody).digest('hex');
  const received = Buffer.from(signatureHeader.toLowerCase(), 'utf8');
  const calculated = Buffer.from(expected, 'utf8');

  return received.length === calculated.length &&
    timingSafeEqual(received, calculated);
}
```

Trong hệ thống thực, middleware cần giữ được **raw body** trước khi parse JSON và xác thực chữ ký **trước** khi xử lý sự kiện. Thêm ràng buộc event type, repository ID, retry/deduplication và kiểm soát quyền của downstream service. Chỉ nhìn địa chỉ IP gửi webhook hoặc tin trường `repository` trong payload **chưa đủ** để xác minh nguồn.

## 8. Triển khai chính sách cấp quyền tối thiểu theo từng bước

```mermaid
flowchart TD
    A["Liệt kê bot, job CI, runner và integration"] --> B["Ghi rõ mục đích, tài nguyên, thao tác"]
    B --> C["Chọn credential có phạm vi nhỏ nhất"]
    C --> D["Chọn scope và thời hạn"]
    D --> E["Lưu secret ở phạm vi môi trường phù hợp"]
    E --> F["Thử hành động được phép"]
    F --> G["Thử hành động phải bị từ chối"]
    G --> H["Ghi owner, rà soát và luân chuyển"]
    H --> I["Theo dõi, thu hồi khi không còn dùng"]
```

### 8.1. Bản ghi cấp quyền mẫu

Trước khi cấp token, ghi tối thiểu:

```yaml
# Đây là biểu mẫu chính sách minh họa, KHÔNG phải YAML cấu hình của Bitbucket.
identity: ci-test-api
owner: payments-platform
purpose: "Clone payments-api de chay unit test"
resource: "repository: acme-engineering/payments-api"
actions:
  - read-repository
credential_type: repository-ssh-access-key
environment: ci-test
expires_or_review_at: "Theo chinh sach luan chuyen cua to chuc"
revocation_owner: payments-platform
negative_checks:
  - "Khong push duoc"
  - "Khong sua duoc repository settings"
```

YAML chỉ để mô tả và làm bằng chứng xét duyệt; không lưu private key hay giá trị token trong hồ sơ. Những hệ thống không hỗ trợ ngày hết hạn tự động phải có lịch kiểm tra và thu hồi thủ công.

### 8.2. Kiểm thử cả đường đi được phép và bị từ chối

Một kiểm thử quyền tốt phải chứng minh được **cả hai chiều**:

- **Positive test:** `ci-test-api` có thể clone `payments-api` và đọc commit được cấp phép.
- **Negative test:** cùng credential đó **không** push vào branch, **không** truy cập repository khác ngoài phạm vi, **không** sửa cấu hình.
- **Deployment test:** job staging chỉ truy cập tài nguyên staging; production secret không xuất hiện trong runtime/log/artifact của job test.
- **Webhook test:** thông điệp có chữ ký đúng được xử lý; thông điệp sai, thiếu chữ ký, sai event hoặc sai repository bị từ chối.
- **Revocation test:** sau khi thu hồi token/key, các kết nối mới không còn quyền; xác minh tích hợp thay thế vẫn hoạt động.

Kiểm thử từ chối quyền nên thực hiện trên môi trường thử nghiệm hoặc bằng yêu cầu **không gây thay đổi** khi có thể, để không tạo commit, PR hay triển khai ngoài ý muốn.

## 9. Quản lý vòng đời credential

Một token “chỉ đọc” vẫn có thể làm lộ mã nguồn riêng tư. Vì vậy chính sách quyền tối thiểu phải đi cùng quản lý vòng đời.

| Giai đoạn | Hành động cần làm |
| --- | --- |
| **Tạo** | Có owner, mục đích, scope, tài nguyên, ngày hết hạn và bằng chứng phê duyệt. |
| **Lưu** | Secret store/secured variables phù hợp; không đưa vào Git, PR, issue, chat, ảnh chụp hay log. |
| **Sử dụng** | Cấp vào đúng job, đúng môi trường; tránh in secret, truyền qua tham số CLI/log hoặc lưu vào artifact. |
| **Theo dõi** | Biết hệ thống nào dùng credential; rà soát nhật ký truy cập/hoạt động khả dụng và phát hiện sử dụng ngoài mong đợi. |
| **Luân chuyển** | Tạo credential mới với phạm vi tương đương hoặc hẹp hơn, cập nhật consumer, kiểm thử, sau đó thu hồi credential cũ. |
| **Thu hồi** | Xóa token/key khi job ngừng chạy, khi thành viên chuyển nhóm, khi integration bị gỡ hoặc khi nghi ngờ rò rỉ. |

**Lưu ý:** Token mới thay thế token cũ phải được kiểm tra quyền từ đầu. Sao chép toàn bộ scope từ token cũ mà không rà soát có thể duy trì sai lầm phân quyền trong nhiều năm.

### 9.1. Khi phát hiện secret bị lộ

1. Ghi lại nơi và thời điểm có dấu hiệu lộ; thông báo người phụ trách bảo mật/owner theo quy trình.
2. **Thu hồi hoặc vô hiệu hóa credential** đã lộ sớm nhất có thể và cấp credential thay thế có phạm vi hẹp.
3. Xác minh log sử dụng và tác động đến repository, Pipelines, deployment hoặc dịch vụ ngoài.
4. Làm sạch dữ liệu tiết lộ khỏi log, artifact, issue, PR và lịch sử Git theo phương án phù hợp; **chỉ xóa dòng chứa secret trong commit mới là chưa đủ**.
5. Kiểm thử lại automation bằng credential mới; ghi nhận nguyên nhân và cải thiện cách lưu/cấp secret.

Nếu credential từng có quyền deploy, phải rà soát cả hệ thống đích, không dừng ở việc thay token trong Bitbucket.

## 10. Tình huống thực hành: bot cập nhật dependency

Nhóm Payments muốn tự động đề xuất cập nhật dependency cho `payments-api`, chạy test rồi gửi PR để người rà soát quyết định. Một phương án an toàn:

1. Người quản trị xác định bot chỉ có nhiệm vụ **đọc mã, tạo branch cập nhật và mở PR**; không merge, không deploy.
2. Bot sử dụng credential dành riêng cho repository, với scope vừa đủ cho Git và API tạo PR.
3. `main` được bảo vệ bởi branch restrictions; PR cần reviewer và các merge checks được cấu hình phù hợp.
4. Pipeline chạy lint/test trên PR trong step không có production secret.
5. Chỉ khi PR được merge theo quy trình, pipeline của `main` mới tiến tới bước build/release.
6. Bước deploy production sử dụng credential môi trường riêng, có quyền triển khai và giới hạn kích hoạt theo chính sách.
7. Webhook thông báo PR merged được xác minh bằng HMAC; receiver chỉ gửi thông báo, không có token ghi Git.
8. Mỗi credential có owner, ngày rà soát, cách xoay vòng và cách thu hồi.

Nếu bot bị xâm nhập, kẻ tấn công có thể đề xuất mã độc trong branch bot được quyền ghi; reviewer, merge checks và kiểm soát pipeline giúp giảm khả năng mã đó tự đi vào production. Nếu bot được cấp workspace admin hoặc secret production ngay từ đầu, những rào chắn này có thể mất tác dụng.

## 11. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách giải quyết |
| --- | --- | --- |
| CI clone thất bại nhưng nhà phát triển clone được. | Job dùng SSH key/token khác hoặc không có read repository. | Kiểm tra identity thực sự của CI, access key và quyền kho. |
| Bot đọc được mã nhưng không tạo PR. | Thiếu scope API tạo PR hoặc quyền ghi branch; sai repository. | Tra scope endpoint và bổ sung đúng quyền cần thiết; giữ branch restrictions. |
| Bot chỉ cần test nhưng được cấp workspace admin. | Cấp quyền dựa vào tiện lợi. | Thu hồi quyền rộng, thay bằng repo SSH access key chỉ đọc hoặc token phạm vi repo. |
| Pipeline PR thấy production secret. | Secret đặt ở phạm vi quá rộng hoặc job không được cô lập. | Chuyển credential về deployment environment, kiểm soát ai sửa/chạy pipeline và giới hạn runner. |
| Runner truy cập được tài nguyên ngoài project. | Runner/instance profile có quyền cloud hoặc mạng quá rộng. | Thu hẹp quyền hệ điều hành, cloud IAM và network policy. |
| Webhook giả kích hoạt workflow. | Receiver thiếu HMAC verification và kiểm tra event/repository. | Bật secret, kiểm tra chữ ký trên raw body, allowlist và idempotency. |
| Token hết hạn làm automation dừng. | Không có owner/lịch luân chuyển. | Theo dõi hạn dùng, thay token có kiểm soát và xác minh trước khi thu hồi token cũ. |
| Token bị thu hồi nhưng job khác vẫn chạy bằng token đó. | Dùng chung credential ở nhiều nơi. | Tìm và phân tách consumer; cấp token riêng từng ứng dụng/nhiệm vụ. |

## 12. Checklist trước khi đưa bot hoặc CI vào hoạt động

**Phạm vi và quyền**

- [ ] Có mô tả nhiệm vụ, owner và danh sách repository/môi trường cần truy cập.
- [ ] Đã chọn access key/token/OAuth phù hợp và chỉ cấp scope cần thiết.
- [ ] Không dùng tài khoản workspace admin cho job thường ngày nếu không có nhu cầu quản trị.
- [ ] Đã kiểm tra branch restrictions, quyền PR và merge checks cho bot có khả năng ghi mã.
- [ ] Đã thử cả hành động được phép và hành động phải bị từ chối.

**Secret, pipeline và runner**

- [ ] Credential nằm trong secret store/secured variables, không ở Git hoặc log.
- [ ] Test PR không có credential production; môi trường deploy được tách phù hợp.
- [ ] Runner được giới hạn quyền hệ điều hành, mạng và dịch vụ ngoài Bitbucket.
- [ ] Quyền triển khai, trigger và bảo vệ môi trường đã được kiểm tra theo gói sử dụng.
- [ ] Webhook receiver xác minh HMAC, event và repository trước khi xử lý.

**Vận hành lâu dài**

- [ ] Có thời hạn hoặc lịch rà soát credential và người chịu trách nhiệm thu hồi.
- [ ] Đã ghi cách luân chuyển token/key không làm gián đoạn hệ thống.
- [ ] Có khả năng xác định automation nào sử dụng từng credential.
- [ ] Có quy trình ứng phó khi secret bị lộ hoặc token bị dùng ngoài dự kiến.
- [ ] Khi gỡ bỏ integration, đã thu hồi key/token, webhook và quyền ngoài hệ thống.

## 13. Tài liệu tham khảo

Các tài liệu chính thức sau giúp đối chiếu tên quyền, tính năng và giới hạn theo phiên bản Bitbucket Cloud đang sử dụng:

- [Atlassian — Access tokens](https://support.atlassian.com/bitbucket-cloud/docs/access-tokens/): phân biệt token theo repository, project và workspace.
- [Atlassian — API tokens](https://support.atlassian.com/bitbucket-cloud/docs/api-tokens/): token gắn với người dùng và scope.
- [Atlassian — Set up Repository Access keys on Linux](https://support.atlassian.com/bitbucket-cloud/docs/set-up-repository-access-keys-on-linux/): khóa SSH chỉ đọc cho một repository.
- [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): biến ở workspace/repository/deployment và secured variables.
- [Atlassian — Set custom deployment permissions](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/): điều kiện và giới hạn cấp quyền deploy.
- [Atlassian — Manage webhooks](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/): webhook secret và xác minh HMAC.

## 14. Ghi nhớ

Cấp quyền tối thiểu cho bot và CI bắt đầu bằng **xác định nhiệm vụ và phạm vi**, sau đó mới chọn credential. Tác vụ chỉ clone nên dùng cơ chế chỉ đọc như repository SSH access key; bot tạo PR cần quyền ghi và API scope vừa đủ nhưng vẫn phải qua review/merge checks; deployment cần credential riêng theo môi trường; webhook receiver cần xác thực chữ ký chứ không mặc nhiên cần token Git. Giới hạn secret theo job và môi trường, bảo vệ runner, kiểm thử cả quyền được phép lẫn bị từ chối, và quản lý vòng đời token sẽ giúp nhóm cộng tác và phát hành trên Bitbucket với phạm vi rủi ro nhỏ hơn.
