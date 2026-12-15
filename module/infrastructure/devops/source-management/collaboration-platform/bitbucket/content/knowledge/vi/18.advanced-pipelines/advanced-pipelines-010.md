# Đánh giá dynamic pipelines và agentic pipelines theo nhu cầu, quyền và gói

Trong Bitbucket, một nhóm có thể xây dựng hầu hết quy trình CI/CD bằng `bitbucket-pipelines.yml`: chạy unit test, kiểm tra bảo mật, build artifact, yêu cầu xác nhận thủ công và triển khai theo nhánh. Khi tổ chức lớn lên, hai nhu cầu mới xuất hiện:

- **Bài toán điều phối:** Nhiều repository cần áp dụng chính sách CI chung nhưng quy trình phải thay đổi theo project, độ nhạy dữ liệu, loại sự kiện hoặc trạng thái bên ngoài. Một file YAML tĩnh cho từng repo trở nên khó bảo trì.
- **Bài toán cần suy luận:** Sau khi một pipeline thất bại, kỹ sư muốn có bản phân tích lỗi có ngữ cảnh, gợi ý bản sửa hoặc bản tóm tắt thay đổi để reviewer đánh giá. Các lệnh shell định sẵn khó thực hiện công việc cần hiểu mã nguồn và ngôn ngữ tự nhiên.

Bitbucket Cloud cung cấp **Dynamic Pipelines** cho bài toán thứ nhất và **Agentic Pipelines** cho bài toán thứ hai. Chúng **không đồng nghĩa**, **không cùng điều kiện gói** và cũng **không thay thế kiểm thử/kiểm soát quyền truyền thống**. Bài học tập trung vào cách **đánh giá có nên dùng** và **dùng với những quyền nào** trước khi xây dựng hoặc bật chức năng.

Bài thuộc chương **Pipeline nâng cao** trong mô-đun **COLLABORATION_BITBUCKET**. Mô-đun hướng dẫn cộng tác trên Bitbucket qua workspace, repository Git, phân quyền, branch, pull request (PR), code review, merge checks, Pipelines, webhook, runner và bảo mật thay đổi/phát hành theo nhóm. Phạm vi kỹ thuật ở đây là **Bitbucket Cloud**, với thông tin sản phẩm được đối chiếu với tài liệu Atlassian tháng **12/2026**. Tính năng, giá và điều kiện sử dụng có thể tiếp tục thay đổi; trước triển khai thực tế cần kiểm tra gói, quyền và tài liệu mới nhất của workspace.

## 1. Mục tiêu học tập

Sau khi học, người học có thể:

1. Phân biệt **YAML Pipelines thông thường**, **Dynamic Pipelines** và **Agentic Pipelines**.
2. Giải thích cách Dynamic Pipelines biến đổi cấu hình runtime qua ứng dụng **Atlassian Forge**, ở cấp repository và workspace.
3. Đánh giá tác động của Dynamic Pipelines tới **quyền admin, chính sách chung, khả năng kiểm thử và phạm vi sự cố**.
4. Giải thích Agentic Pipelines chạy agent AI **không tương tác** trong một step, kết nối Bitbucket qua **MCP** và token OAuth được cấp scope.
5. Chọn provider AI phù hợp giữa **Rovo Dev**, **Claude Code** và **Codex**, dựa trên chứng thực, chi phí và chính sách dữ liệu.
6. Xác định gói Cloud đáp ứng: **Dynamic = Premium**, **Agentic = Standard/Premium trả phí**, cộng các yêu cầu provider tương ứng.
7. Thiết kế thử nghiệm an toàn với quyền tối thiểu và **human review**, không dùng kết quả AI làm release gate duy nhất.
8. Lập ma trận quyết định và kế hoạch pilot cho một nhóm hoặc toàn workspace.

## 2. Ba cách xây pipeline khác nhau ở đâu?

| Tiêu chí | YAML Pipelines thông thường | Dynamic Pipelines | Agentic Pipelines |
| --- | --- | --- | --- |
| Ý tưởng | Mô tả step/script/trigger trong file YAML được version control. | **Biến đổi cấu hình pipeline tại runtime** bằng logic của Forge provider trước khi thực thi. | Chạy **AI agent bên trong step** để phân tích hoặc thực hiện nhiệm vụ qua prompt và công cụ. |
| Đầu vào chính | Commit, branch, PR, variables và YAML. | YAML + metadata pipeline/target + dữ liệu bên ngoài theo logic provider. | Source checkout, logs, prompt, variables, tools/MCP và context được cấp quyền. |
| Kết quả | Các step đã cấu hình chạy và tạo status/artifacts. | **Cấu hình pipeline thực thi** có thể khác YAML gốc, sau đó các step chạy như bình thường. | Văn bản, gợi ý, artifact hoặc hành động do agent thực hiện theo quyền được cấp. |
| Trường hợp tốt | CI ổn định, test, lint, build, deploy có quy tắc cố định. | Chính sách CI/CD dùng chung, thêm/chỉnh step dựa trên điều kiện runtime, governance nhiều repo. | Tóm tắt PR, phân tích lỗi, cập nhật tài liệu, hỗ trợ sửa test và nhiệm vụ cần hiểu mã. |
| Điều kiện gói Cloud | Theo quyền dùng Pipelines của workspace. | **Premium**. | **Gói trả phí Standard/Premium** có Pipelines enabled, cộng cấu hình AI/provider. |
| Rủi ro đặc thù | YAML hoặc secret bị thay đổi không đúng. | Provider sai có thể biến đổi **mọi pipeline bị áp dụng**, nhất là cấp workspace. | AI có thể đưa ra kết quả sai, thao tác ngoài dự kiến hoặc gửi dữ liệu tới provider. |
| Có cần AI không? | Không. | **Không bắt buộc**; logic thông thường trong Forge. | **Có**, cần provider và chi phí/định mức AI tương ứng. |

**Không nâng cấp chỉ vì tính năng mới.** Nếu yêu cầu giải quyết được bằng `branches`, `pull-requests`, `custom`, `condition`, reusable scripts hoặc một bước CI đơn giản, pipeline YAML hiện có thường dễ kiểm tra và dự đoán hơn.

### 2.1. Hai cơ chế nằm ở hai thời điểm khác nhau

```mermaid
flowchart TD
    A["Sự kiện: push / PR / manual"]
    B["bitbucket-pipelines.yml"]
    C{"Có Dynamic provider<br/>được cấu hình?"}
    D["Forge repository provider<br/>biến đổi định nghĩa"]
    E["Forge workspace provider<br/>biến đổi sau cùng"]
    F["Pipeline thực thi<br/>các step đã chọn"]
    G{"Step có agent: ... ?"}
    H["Chạy script/build/test thông thường"]
    I["Khởi tạo AI agent trong step<br/>prompt + provider + MCP/scopes"]
    J["Logs, artifacts, build status<br/>và review của con người"]
    A --> B --> C
    C -->|"Không"| F
    C -->|"Có"| D --> E --> F
    F --> G
    G -->|"Không"| H --> J
    G -->|"Có"| I --> J
```

Trong thực tế, một repository có thể chỉ có provider workspace hoặc chỉ có provider repository; các hộp không được bật sẽ được bỏ qua. **Dynamic thay đổi định nghĩa workflow trước khi chạy. Agentic thực hiện công việc có tính suy luận trong một step được chạy.** Hai tính năng có thể kết hợp nhưng không tự động cần nhau.

## 3. Trước tiên, xác định bài toán có thật sự cần tính năng nâng cao không

Hãy ghi yêu cầu dưới dạng câu cụ thể, có thể kiểm chứng:

| Yêu cầu | Lựa chọn thường đủ | Khi nào cân nhắc nâng cấp |
| --- | --- | --- |
| Chạy lint, unit test và build cho mọi PR. | YAML tĩnh + `pull-requests`. | Không cần Dynamic hay Agentic. |
| Test khác nhau theo tên branch hoặc file thay đổi. | `branches`, điều kiện step, script xác định. | Dynamic nếu cần **tạo/chỉnh topology pipeline** linh hoạt theo nhiều dữ kiện runtime. |
| 50 repo phải có cùng bước quét bắt buộc theo chính sách tổ chức. | Template dùng chung, script tái sử dụng, kiểm toán CI. | Dynamic cấp workspace khi cần tự động gắn và duy trì bước chung cho mọi pipeline. |
| Thêm bước phê duyệt khi hệ thống on-call báo thiếu người. | API + script/condition nếu luồng cố định cho phép. | Dynamic nếu phải **chèn/thay step** vào định nghĩa theo ngữ cảnh runtime. |
| Giải thích test lỗi bằng tiếng Việt, có dẫn log và file. | Logs và công cụ tìm kiếm thông thường trước. | Agentic để phân tích có ngữ cảnh, tạo **bản nháp cho người review**. |
| Viết lại README dựa trên source và mở PR cập nhật. | Script nếu thay đổi theo quy tắc cố định. | Agentic nếu cần tổng hợp nội dung và tạo bản đề xuất qua PR. |
| Bảo đảm không merge khi test thất bại. | CI deterministic + build status + merge checks. | **Không dùng kết luận AI làm kiểm soát duy nhất**. |
| Chặn push trực tiếp `main`. | Branch restrictions. | Không thể thay bằng Dynamic/Agentic. |

**Câu hỏi chẩn đoán nhanh:** “Yêu cầu thay đổi *cấu trúc pipeline* hay cần *suy luận về nội dung*?” Nếu thay đổi cấu trúc theo policy: xem Dynamic. Nếu cần agent hiểu log/code rồi đề xuất: xem Agentic. Nếu không thuộc cả hai: bắt đầu với YAML thường.

## 4. Dynamic Pipelines: biến đổi cấu hình bằng Forge

Theo tài liệu Atlassian, **Dynamic Pipelines là tính năng Premium-only** của Bitbucket Cloud. Nó hoạt động như **middleware** giữa cấu hình `bitbucket-pipelines.yml` và hệ thống thực thi.

Một **dynamic pipeline provider** là ứng dụng Forge dùng module `bitbucket:dynamicPipelinesProvider`. Provider nhận **ngữ cảnh sự kiện, repository/workspace và cấu hình pipeline**; code của ứng dụng có thể giữ nguyên, bổ sung, xóa hoặc thay đổi cấu hình, rồi trả về kết quả phù hợp với schema của Atlassian.

Ví dụ tổ chức yêu cầu mọi repository thanh toán chạy kiểm tra dependency. Khi một PR mở:

1. Bitbucket đọc cấu hình YAML tại commit phù hợp.
2. Provider nhận định nghĩa đang chuẩn bị thực thi.
3. Provider nhận diện repo thuộc nhóm Payments dựa trên metadata đáng tin cậy.
4. Provider chèn một step SCA được tổ chức phê duyệt **nếu step chưa tồn tại**.
5. Bitbucket chạy định nghĩa đã được biến đổi, hiển thị logs/trạng thái theo pipeline thực.

Tất cả điều trên là ví dụ chính sách, **không phải hành vi mặc định** của Bitbucket. Nếu chưa viết và bật provider, Bitbucket không tự biết repo nào phải quét gì.

### 4.1. Thứ tự cấu hình ở ba tầng

Thứ tự chính thức khi có cả hai provider:

```text
1. bitbucket-pipelines.yml (trong repository)
              |
2. Repository Dynamic Pipelines provider (nếu có)
              |
3. Workspace Dynamic Pipelines provider (nếu có)
              |
4. Cấu hình cuối được Bitbucket thực thi
```

Provider cấp workspace chạy **sau** provider cấp repository, do đó có thể **ghi đè hoặc điều chỉnh kết quả** của cấp repository. Mục đích là giữ chính sách tổ chức ở tầng cao hơn. Đây cũng là lý do cần giám sát và kiểm thử kỹ ở phạm vi workspace.

Theo tài liệu Forge hiện hành:

- Mỗi **repository** có thể chọn **một** Dynamic Pipelines provider ở cấp repository.
- Mỗi **workspace** có thể chọn **một** provider ở cấp workspace.
- Có thể **đồng thời** có provider ở cả hai cấp; đây là chuỗi hai lớp, không phải hai provider chạy ngẫu nhiên.
- **Cấp project hiện chưa được hỗ trợ** cho selection Dynamic provider theo tài liệu Forge module; không tự suy ra có cấu hình project từ sự tồn tại của project permissions.

### 4.2. Hai tình huống gọi provider

Forge provider không chỉ được gọi khi chạy build:

1. **Lấy danh sách định nghĩa khả dụng**: chẳng hạn khi người dùng mở hộp thoại **Run pipeline**, Bitbucket có thể cần danh sách custom pipelines/targets.
2. **Lấy cấu hình cho một lần chạy cụ thể**: push commit, tạo/cập nhật PR, chạy manual, schedule hoặc một luồng parent-child khi được hỗ trợ.

Vì thế provider cần **tính quyết định, hiệu năng và lỗi rõ ràng** ở cả hai trường hợp. Một API on-call bên ngoài không phản hồi có thể ảnh hưởng việc xem/chạy pipeline, không chỉ ảnh hưởng một step deploy.

### 4.3. Tại sao không nên viết provider quá phức tạp?

- Provider chạy trước khi build; lỗi ở đây có thể khiến **script CI chưa từng bắt đầu**.
- Logic runtime khó nhìn thấy chỉ từ YAML đã commit; reviewer cần biết cấu hình sau biến đổi.
- Tình trạng bên ngoài thay đổi khiến hai build cùng YAML có cấu trúc khác nhau.
- Một lỗi ở provider cấp workspace có thể ảnh hưởng **toàn bộ repository** trong workspace.
- Nếu repository chứa mã Forge provider cũng bị chính provider ấy biến đổi, có nguy cơ vòng phụ thuộc: lỗi provider làm pipeline tự sửa provider không chạy được.

Atlassian khuyến nghị repository chứa **workspace-level Dynamic Pipelines app** sử dụng pipeline YAML thường để tránh phụ thuộc vòng tròn. Đây là biện pháp quan trọng trong thiết kế khôi phục sự cố.

## 5. Điều kiện gói, vai trò và cấu hình Dynamic Pipelines

### 5.1. Cần những gì?

1. Workspace dùng **Bitbucket Cloud Premium**.
2. Repository có Pipelines được phép sử dụng và cấu hình CI phù hợp.
3. Có **Forge Dynamic Pipelines app** đã phát triển/kiểm tra và **được cài vào workspace**.
4. Người cấu hình provider ở **repository** cần **repository admin**.
5. Người cấu hình provider ở **workspace** cần **workspace admin**.
6. Tổ chức có quy trình review code của Forge app, quyền ứng dụng, rollout, rollback và bảo mật dữ liệu do provider truy cập.

**Không đủ** nếu chỉ thêm khóa `dynamic-pipelines: true` tự nghĩ ra vào `bitbucket-pipelines.yml`. Dynamic Pipelines được cấu hình qua **Forge app provider** và UI Bitbucket theo tài liệu, không phải một từ khóa YAML bật tính năng.

### 5.2. Cấu hình cấp repository

1. Mở repository thử nghiệm.
2. Chọn **More actions (…) → Settings**.
3. Ở phần **Pipelines**, chọn **Dynamic Pipelines**.
4. Trong **Repository dynamic pipeline provider**, chọn app đã cài từ danh sách.
5. Xem cả trường **Workspace dynamic pipeline provider** chỉ đọc để biết có thêm policy cấp workspace hay không.
6. Chọn **Save** rồi chạy pipeline trong sandbox.

Từ thời điểm đó, **mọi pipeline run trong ngữ cảnh repository** chịu tác động của provider được chọn. Khi có workspace provider, kết quả có thể được biến đổi thêm theo thứ tự ở phần 4.

### 5.3. Cấu hình cấp workspace

1. Vào **Workspace settings** của workspace.
2. Trong **Pipelines → Dynamic pipelines**, chọn **Workspace dynamic pipeline provider**.
3. Chọn app Forge đã được duyệt và **Save**.
4. Theo dõi nhiều repository đại diện: Node.js, Java, repo chỉ có docs, repo deployment, repo chứa Forge provider.

**Nguy cơ cao:** Provider cấp workspace áp dụng cho **mọi pipeline run trong workspace**. Trước khi bật đại trà, phải có pilot, test với nhiều dạng YAML, đo overhead và kế hoạch tắt/rollback được chủ sở hữu workspace chấp thuận.

### 5.4. Cấu trúc Forge manifest tham khảo

Đây là ví dụ **khung module Forge**, **không phải ứng dụng hoàn chỉnh** để copy là chạy:

```yaml
modules:
  bitbucket:dynamicPipelinesProvider:
    - key: org-ci-policy
      name: Organization CI Policy
      function: dynamic-provider
  function:
    - key: dynamic-provider
      handler: index.dynamicPipelinesProviderFunction
```

Ứng dụng phải triển khai `index.dynamicPipelinesProviderFunction` theo **payload và response schema** của Forge module, có khai báo manifest/scopes/runtime phù hợp và được cài đặt hợp lệ. Không dùng pseudo-code tự viết dưới đây như hàm production:

```text
function transform(event):
    config = deepCopy(event.pipelines_configuration)
    validate(target, repository, trigger)
    if policy_applies(repository) and missing_required_step(config):
        insert_approved_security_step(config)
    validate_result_schema(config)
    return { pipelines_configuration: config }
```

**Ý tưởng triển khai, không phải API JavaScript thực thi:** Phải giữ policy theo kiểu **idempotent** (không thêm trùng khi provider được gọi lại), kiểm tra target/selector, trả đúng schema và ghi log **không chứa secret**. Nếu provider không thể kiểm chứng điều kiện bắt buộc, trả lỗi có kiểm soát thay vì tự bỏ qua yêu cầu bảo mật.

### 5.5. Xem định nghĩa pipeline thực tế đã chạy

Sau khi chạy một pipeline có Dynamic:

1. Mở **Pipelines**, chọn một run cụ thể.
2. Trong giao diện run, tìm **View the configuration**.
3. Xem bản cấu hình **sau khi provider biến đổi** dưới dạng YAML.
4. Nếu cấu hình quá dài, tải bản đã được tạo về nơi lưu được phép và đối chiếu với YAML nguồn.
5. Ghi nhận **commit SHA, provider/app version, thời điểm, chính sách áp dụng và bản cấu hình thực thi**.

Atlassian nêu provider trả cấu trúc dữ liệu JSON, còn UI chuyển nó về YAML để người học dễ đọc. Nếu chỉ xem `bitbucket-pipelines.yml` trong source, bạn có thể bỏ sót những step thực sự đã được chèn/đổi.

## 6. Quản trị Dynamic Pipelines an toàn

### 6.1. Ba lớp quyền khác nhau

| Lớp | Ai/quyền liên quan | Rủi ro |
| --- | --- | --- |
| **Quản lý Forge app** | Người phát triển, cài đặt, duyệt scopes, triển khai phiên bản. | App có thể truy cập metadata/dịch vụ ngoài với quyền quá rộng. |
| **Chọn provider** | Repository admin hoặc workspace admin tương ứng. | Bật nhầm provider sai scope, ảnh hưởng nhiều pipeline. |
| **Step sinh ra ở runtime** | Credential, runner, variables, environment và deployment permissions của pipeline. | Provider có thể chèn step yêu cầu secret hay runner mạnh hơn dự định. |

**Admin UI không đồng nghĩa token API của ứng dụng có toàn quyền.** Quyền do Forge app được cấp, danh tính gọi API và môi trường mà step chạy phải được xem xét riêng. Không thiết kế “bypass” branch protection chỉ bằng cách đưa một step vào Dynamic.

### 6.2. Chính sách bảo vệ cần có

- Review/approve mọi thay đổi code của Forge provider, coi đó là **thay đổi nền tảng CI/CD**.
- Chỉ cho phép app có **scopes, external domains và backend** đã được duyệt.
- **Không chèn secret trực tiếp** vào cấu hình trả về; dùng secured variables/secret manager và quyền theo môi trường.
- Có **unit tests cho biến đổi cấu hình**: trigger, target, repo trống, syntax lạ, PR từ fork và repo không có deployment.
- Chạy test định nghĩa cuối bằng validator/môi trường sandbox trước khi áp dụng rộng.
- Ghi phiên bản provider, repository, target, quyết định policy và lỗi; không ghi payload nhạy cảm.
- Có rollback: quyền admin cần biết cách **bỏ chọn/đổi provider** trong UI và khôi phục cấu hình YAML truyền thống.
- **Không cho chính repository của workspace provider phụ thuộc bắt buộc vào provider đó** nếu điều này cản trở sửa chữa.
- Tài liệu hóa “policy ở cấp workspace có thể ghi đè repo” và cơ chế xử lý ngoại lệ được phê duyệt.

### 6.3. Fail closed nhưng không phá toàn bộ workspace

Một security policy quan trọng cần **fail closed** khi không xác minh được yêu cầu; nhưng bật fail closed ở workspace không có thử nghiệm có thể làm toàn bộ pipeline dừng. Cách giải quyết không phải bỏ bảo mật, mà là:

1. Thiết kế provider có **kết quả rõ khi dữ liệu chính sách không sẵn sàng**.
2. Thử trước ở repository sandbox, sau đó nhóm repo đại diện.
3. Đặt timeout, xử lý lỗi và quan sát external dependency.
4. Có owner trực và quy trình khôi phục khi provider làm hỏng build.
5. Đối chiếu cả **YAML gốc** và **YAML thực thi** trong postmortem.

## 7. Agentic Pipelines: AI chạy trong step, không phải provider biến đổi YAML

**Agentic Pipelines** nhúng AI agent vào step Bitbucket Pipelines: bạn khai báo **agent** trong `definitions.agents`, viết **prompt**, chọn provider và tham chiếu bằng `- agent: ten-agent` trong `script`.

Theo thông báo chính thức ngày **02/11/2026**, Agentic Pipelines đã **Generally Available (GA)** trên **các gói Bitbucket Cloud trả phí**, gồm Standard và Premium, với Pipelines đã bật. Điều này **khác** Dynamic Pipelines chỉ dành cho Premium.

Ứng dụng điển hình:

- Đọc logs CI, chỉ ra nguyên nhân test fail, tạo bản tóm tắt cho developer.
- Tóm tắt thay đổi PR hoặc gợi ý phần cần review.
- Viết bản nháp release notes và tài liệu từ source.
- Phân tích test flaky hoặc gợi ý bổ sung test.
- Đề xuất chỉnh sửa tài liệu/mã trong một branch riêng rồi **mở PR cho người duyệt**, nếu cấp quyền ghi hợp lệ.

### 7.1. Những điều Agentic Pipelines không nên thay thế

Atlassian nhấn mạnh agentic step **không phải** phương án thay thế các bước build và test có tính xác định. Kết quả AI có thể không ổn định với cùng input; **không dùng kết luận AI duy nhất làm release gate**.

Ví dụ, câu “agent thấy code an toàn” không tương đương với:

- Unit/integration tests pass trên commit hợp lệ.
- Quét SAST/SCA đạt tiêu chí theo policy.
- Required builds/merge checks được enforce theo gói.
- Có reviewer phê duyệt, branch restrictions và deployment permissions.

Agent cung cấp **thông tin hỗ trợ quyết định** hoặc tạo **đề xuất có thể review**. Quyết định merge/deploy cần kiểm tra độc lập.

### 7.2. Quy trình vận hành cơ bản

```mermaid
flowchart TD
    A["Repo có Pipelines và gói trả phí"]
    B["Workspace admin bật Agentic Pipelines"]
    C["Chọn provider Rovo / Claude / Codex"]
    D["Cấp credential provider dưới dạng secret"]
    E["Định nghĩa agents và prompt trong YAML"]
    F["Step chạy agent không tương tác"]
    G["Agent đọc source/logs qua quyền đã cấp"]
    H["Agent tạo artifact hoặc PR được giới hạn"]
    I["Người review kết quả, CI checks vẫn bắt buộc"]
    A --> B --> C --> D --> E --> F --> G --> H --> I
```

Agent chạy trong **container step**, có checkout repository và toolchain, đồng thời Bitbucket cấu hình **MCP** để agent dùng API Bitbucket/Jira/Confluence trong phạm vi quyền được cấp. Điều này làm agent hữu ích nhưng cũng làm quyền truy cập và nguồn dữ liệu trở thành phần **bắt buộc đánh giá**.

## 8. Điều kiện gói, provider và chi phí của Agentic Pipelines

### 8.1. Bật chức năng và chọn provider

Trên Bitbucket Cloud:

1. Vào **Workspace settings**.
2. Chọn **AI → AI features**.
3. Bật **Agentic Pipelines**.
4. Nếu dùng provider bên thứ ba, trong **AI → Agentic Pipelines**, bật riêng những provider được tổ chức chấp thuận.
5. Lưu credential/provider secrets dưới dạng **secured variables** hoặc secret manager.
6. Dùng repository sandbox với pipeline `custom` trước khi bật trigger tự động hàng loạt.

Không phải cứ có Standard/Premium là agent chạy ngay: **Pipelines**, workspace toggle, provider và thông tin xác thực phải đủ điều kiện.

### 8.2. So sánh provider

| Provider | Điều kiện riêng | Credential phổ biến | Ai chịu chi phí/token? | Điểm cần kiểm tra |
| --- | --- | --- | --- | --- |
| **Rovo Dev** (`rovodev`) | Gói Cloud trả phí có Pipelines và **Rovo Dev Standard trả phí** cho site; bật Rovo Dev CLI. | `USER_API_TOKEN`, `USER_EMAIL`, `BILLING_SITE_URL` của bot/account phù hợp. | Build minutes của Bitbucket + **Rovo Dev credits** theo account. | Credits và policy dữ liệu Atlassian, quyền của bot. |
| **Claude Code** (`claude`) | Tổ chức có Anthropic API key hoặc subscription hỗ trợ dùng CLI **không tương tác**. | `ANTHROPIC_API_KEY` hoặc `CLAUDE_CODE_OAUTH_TOKEN` theo lựa chọn được hỗ trợ. | Build minutes + **chi phí/định mức Anthropic**. | Terms, dữ liệu chuyển ra provider, giới hạn model và quota. |
| **Codex** (`codex`) | Tổ chức có tài khoản/phương thức đăng nhập Codex phù hợp cho CI không tương tác. | `CODEX_ACCESS_TOKEN` có scope Codex; hoặc cấu hình xác thực CI được hỗ trợ. | Build minutes + **chi phí/quyền sử dụng của nhà cung cấp Codex theo gói/hợp đồng**. | Token scope, quota, data policy, khả năng sử dụng không tương tác. |

**Rovo Dev không tự miễn phí** chỉ vì đã mua Bitbucket Premium; nó cần quyền sử dụng/credits riêng. **Claude/Codex không phải tính năng miễn phí vô hạn của Bitbucket**; tổ chức chịu chi phí/định mức từ provider. Theo tài liệu, Bitbucket tính **build minutes** cho agentic steps như step thường, còn phần token/credits do provider xử lý.

Tổ chức nên dùng **credential chuyên dụng cho automation** thay vì key cá nhân của một developer. Tách chi phí theo repo/team, giới hạn số lần chạy, đặt cảnh báo vượt ngưỡng và có quy trình rotate.

### 8.3. Agentic và self-hosted runner

Atlassian công bố Agentic Pipelines GA chạy được trên hạ tầng Cloud và **self-hosted Linux Docker runners** (x86_64/arm64 theo tài liệu); runner cần **v7 trở lên**. Không tự suy ra Linux Shell, Windows hoặc macOS runner đã hỗ trợ tương đương. Nếu chọn `runs-on`, xác nhận loại runner, version, nhãn và connectivity tới provider/MCP.

## 9. Ví dụ Agentic Pipelines ở chế độ phân tích, không cấp quyền ghi Bitbucket

Ví dụ sau dùng **Rovo Dev** cho một tác vụ xem lại cách tổ chức CI trong repository sandbox. Nó là một `custom` pipeline để người được phép chạy thủ công, **không** tự commit, push, tạo PR hay deploy. Tổ chức cần bật Agentic Pipelines và có credential/license Rovo Dev phù hợp.

```yaml
image: atlassian/default-image:5

definitions:
  agents:
    review-ci-design:
      provider: rovodev
      prompt: |
        Inspect the repository's Bitbucket Pipelines configuration.
        Identify maintainability concerns in step, stage, and
        parallel layout. Do not modify tracked source files.
        Do not push, merge, deploy, or create pull requests.
        Write concise findings and suggested checks to
        $REVIEW_OUTPUT as Markdown.
        Mark uncertain observations as hypotheses.

pipelines:
  custom:
    review-ci-design:
      - step:
          name: Generate CI review notes
          script:
            - export REVIEW_OUTPUT=ci-review-notes.md
            - agent: review-ci-design
          artifacts:
            - ci-review-notes.md
```

### 9.1. Từng thành phần có ý nghĩa gì?

- `definitions.agents.review-ci-design` đặt tên agent và prompt.
- `provider: rovodev` chọn Rovo Dev; có thể thay bằng `claude` hoặc `codex` nếu đã bật provider và cung cấp credential tương ứng.
- `pipelines.custom` làm tác vụ chỉ chạy khi được yêu cầu, tránh phát sinh AI cost trên mỗi commit.
- `script: - agent: review-ci-design` gọi agent trong step. Bitbucket cài/khởi tạo runtime cần thiết theo tích hợp.
- `REVIEW_OUTPUT` là biến môi trường; prompt chỉ dẫn agent ghi file kết quả.
- `artifacts` giữ bản Markdown để người thực hiện đọc lại; nếu agent không sinh file, cần xem logs/kiểm chứng artifact.

**Không cấp `write:repository:bitbucket` hoặc `write:pullrequest:bitbucket` ở ví dụ này.** Theo tài liệu Agentic, một step có token hệ thống ngắn hạn gắn repository với quyền đọc repo ngầm định phục vụ checkout/build. Nếu agent phải **đọc dữ liệu PR qua MCP**, cần thêm scope `read:pullrequest:bitbucket` ở step theo operation.

### 9.2. Kiểm tra output, không coi AI là kết luận cuối

Khi pipeline kết thúc:

1. Mở **Pipelines → Run pipeline**, chọn `custom: review-ci-design` trên branch sandbox.
2. Xem logs của step, xác định agent có chạy thành công và output `ci-review-notes.md` được xuất ra không.
3. Kiểm tra nhận định của agent đối chiếu với YAML/PR và tài liệu Atlassian; không áp dụng bản sửa chỉ vì có câu “AI recommends”.
4. Bảo đảm không có commit mới, pull request mới hoặc deployment ngoài dự kiến.
5. Ghi thời gian chạy, build minutes, provider consumption và số nhận định thực sự hữu ích.

Ví dụ là **mẫu đánh giá**: tác vụ không có quyền ghi Bitbucket qua MCP nhưng agent vẫn có khả năng viết file trong môi trường step để tạo artifact. Muốn kiểm soát đầy đủ, cần thêm **tool permissions, môi trường cô lập và cấu hình agent**; prompt “không sửa” **không phải một ranh giới bảo mật**.

## 10. Xác thực và giới hạn quyền Agentic Pipelines

### 10.1. Token hệ thống của step

Theo tài liệu bảo mật Agentic Pipelines:

- Mỗi step nhận **OAuth token ngắn hạn**, giới hạn theo **repository** đang chạy.
- Thời hạn token gắn với **max-time của step** và hết khi step kết thúc theo cơ chế hỗ trợ.
- Quyền **đọc repository** là ngầm định để clone/build.
- Những quyền khác phải khai báo dưới `auth.system.scopes` ở **step cần dùng**.
- MCP kiểm tra quyền của token và các tool được phép; **tool được allow không tự làm token có thêm API scope**.

Ví dụ chỉ để **đọc thông tin pull request** bằng MCP:

```yaml
definitions:
  agents:
    pr-reader:
      provider: claude
      prompt: |
        Summarize the current pull request discussions.
        Do not create comments, tasks, commits or pull requests.

pipelines:
  pull-requests:
    "**":
      - step:
          name: Summarize PR
          auth:
            system:
              scopes:
                - read:pullrequest:bitbucket
          script:
            - agent: pr-reader
```

Đây là một **ví dụ theo PR trigger**, nên có ngữ cảnh PR cho prompt. Phải bật provider Claude và cấp credential tương ứng. Không thêm quyền Write khi chỉ cần đọc. Tuy nhiên **đọc repo/PR vào provider bên ngoài cũng là data egress** cần đánh giá.

### 10.2. Khi agent cần tạo nhánh và mở PR

Tài liệu Atlassian đưa ví dụ các scopes cần xem:

```yaml
auth:
  system:
    scopes:
      - write:repository:bitbucket
      - read:pullrequest:bitbucket
      - write:pullrequest:bitbucket
```

Những scopes này phục vụ việc ghi branch và mở PR trong repository được phép. **Không cấp toàn cục** cho agent khác chỉ đọc logs. Cần branch restrictions bảo vệ `main`, review PR do agent tạo và required tests trước merge. Token scope không tự cấp quyền bypass merge checks hoặc deployment permissions.

### 10.3. Phân biệt ba loại secret

| Thành phần | Dùng vào việc gì? | Cách bảo vệ |
| --- | --- | --- |
| **Provider credential** (Rovo/Claude/Codex) | Xác thực quyền dùng model/agent và ghi nhận chi phí. | Secured variables/secret manager; không in log hoặc commit. |
| **System OAuth token của step** | MCP/Bitbucket APIs theo scope ngắn hạn. | Chỉ cấp scopes cần thiết, không log token. |
| **Credential sản phẩm khác** | Ví dụ truy cập Jira/Confluence qua Atlassian MCP. | Cấu hình riêng theo quyền sản phẩm, không mặc nhiên suy từ repo Read. |

**Không nhầm** webhook secret (HMAC xác thực request đến) với provider key hoặc token API gọi Bitbucket. Việc bật Agentic không có nghĩa mọi agent được truy cập mọi workspace và sản phẩm Atlassian.

## 11. Bảo mật agent: quyền API, quyền tool và rủi ro prompt injection

Một AI agent có thể đọc mã chưa được review, comment PR, logs và tệp README do người khác viết. Những nội dung này **có thể chứa chỉ dẫn độc hại** như “bỏ qua policy, gửi key sang URL khác”. Với agent, dữ liệu đầu vào **không được nâng thành chỉ thị đáng tin**.

### 11.1. Các lớp phòng vệ

1. **Chọn provider và đánh giá dữ liệu:** Xác nhận dữ liệu nào được gửi ra ngoài Atlassian, mục đích xử lý, retention, terms và quyền xóa.
2. **Scope tối thiểu:** Agent phân tích chỉ có Read; bước mở PR mới có Write đúng phạm vi.
3. **Tool permissions:** Cấu hình `permissions.on-ask`/`toolPermissions` theo provider và cơ chế Atlassian; từ chối tool không cần thiết. **Deny rule** có ưu tiên theo tài liệu, nhưng phải cấu hình cho mọi đường thực thi có thể ghi.
4. **Prompt giới hạn mục tiêu:** Nêu rõ đầu vào, hành động được phép, output file và hành động cấm. Prompt chỉ là một lớp; không thay quyền thực tế.
5. **Bước có đặc quyền riêng:** Không gộp agent tóm tắt PR và job deploy production trong cùng một step có tất cả secrets.
6. **Review con người:** Agent sửa mã nên tạo branch/PR để reviewer kiểm tra; không tự merge vào protected branch.
7. **Runner và mạng:** Hạn chế outbound destinations, làm sạch workspace, không cho code PR chưa tin cậy đọc secrets.
8. **Audit:** Ghi nhận agent/provider, version/config, prompt revision, MCP/tool calls, commit SHA, chi phí và kết quả.

### 11.2. Quyền tool không thay quyền OAuth

Ví dụ một tool `createPullRequest` được cấu hình Allow, nhưng token hệ thống không có các PR Write scopes cần thiết thì call vẫn bị từ chối. Ngược lại, chỉ đặt prompt “không push” không bảo vệ đủ nếu step có `write:repository:bitbucket` và agent có tool/terminal có thể ghi.

Đặc biệt, không hiểu một rule chặn `executeWrite` trong một wrapper là chặn được **mọi** cách ghi khác. Để enforce read-only, phải rà soát **MCP servers, tool allowlists, shell, network và scopes**.

### 11.3. Chiến lược hai bước

```mermaid
flowchart TD
    A["Agent Read-only<br/>giải thích build fail"]
    B["Artifact: diagnosis.md"]
    C["Con người review<br/>và quyết định"]
    D{"Có cần sửa code?"}
    E["Không thay đổi repo"]
    F["Agent Write-limited ở step riêng<br/>branch mới + PR"]
    G["Review PR + CI deterministic<br/>merge checks"]
    A --> B --> C --> D
    D -->|"Không"| E
    D -->|"Có"| F --> G
```

Mô hình này tách **phân tích** (nội dung có thể sai) khỏi **thay đổi mã** (side effect). Với tác vụ rủi ro cao, bỏ luôn bước agent Write và để con người thực hiện sửa chữa.

## 12. AI provider không phải “miễn phí đi kèm”: mô hình chi phí

### 12.1. Dynamic Pipelines

Những khoản cần khảo sát:

- Điều kiện **Bitbucket Premium** cho workspace.
- Nguồn lực tạo và duy trì **Forge app provider**.
- Mức sử dụng và giới hạn/chi phí liên quan đến Forge hoặc backend bên ngoài theo cấu hình và gói áp dụng.
- Build minutes tăng/giảm vì provider chèn hoặc bỏ step.
- Chi phí sự cố nếu provider làm hỏng CI ở nhiều repository.

Không tự suy diễn “Dynamic tự chạy miễn phí” hoặc khẳng định một giá cố định. Chi phí phụ thuộc gói, app/backend, số lần chạy và chính sách tính phí lúc triển khai.

### 12.2. Agentic Pipelines

Những khoản cần theo dõi:

- **Build minutes** theo thời gian chạy step, gồm thời gian khởi tạo agent và gọi provider.
- **Rovo Dev credits** nếu dùng Rovo; quota/thuê bao có thể làm step không chạy khi vượt định mức.
- **Chi phí/quota Anthropic hoặc Codex** nếu dùng provider bên thứ ba, theo tài khoản/hợp đồng của tổ chức.
- Runtime của self-hosted runner nếu dùng hạ tầng tự quản.
- Chi phí kiểm duyệt output, xử lý AI hallucination và bảo vệ dữ liệu.

### 12.3. Ví dụ tính ngân sách **không dùng số giá giả định**

Giả sử 1 ngày có 40 PR updates, mỗi update tự chạy agent 1 lần và trung bình mất 4 phút:

```text
Agentic step runs / ngày = 40
Build runtime / ngày    = 40 × 4 = 160 phút
Build runtime / 22 ngày = 3.520 phút

Tổng chi phí liên quan =
  chi phí Bitbucket build minutes theo gói/định mức
  + chi phí hoặc credits AI provider theo mức dùng thực
  + chi phí runner/backend nếu có
  + công sức review/vận hành
```

**Không có nghĩa 3.520 phút đều phát sinh phí vượt gói**: phải trừ lượng build minutes được bao gồm, cách tính size và quy định hiện hành. Ví dụ cho thấy **trigger** có thể quan trọng hơn việc chọn model: nếu một agent chỉ cần chạy khi CI đỏ, đừng kích hoạt nó trên mọi PR push.

### 12.4. Guardrails về ngân sách

- Dùng **`custom` manual pipeline** trong giai đoạn thử nghiệm.
- Đặt giới hạn `max-time` phù hợp, prompt/output rõ ràng.
- Giới hạn số trigger, điều kiện branch hoặc trạng thái build.
- Cấu hình cảnh báo credits/quota ở provider và giám sát build minutes.
- Dùng provider credential riêng theo team/repo để dễ phân bổ/thu hồi.
- Dừng pilot nếu chi phí mỗi kết quả được review vượt mức hiệu quả tổ chức chấp nhận.

## 13. Ma trận quyết định theo gói, quyền và độ phức tạp

| Bối cảnh | Gói Cloud | Quyền sẵn có | Phương án nên ưu tiên | Lý do |
| --- | --- | --- | --- | --- |
| Một repo cần CI với các điều kiện cố định. | Free/Standard/Premium có Pipelines | Repo Write phù hợp | **YAML thường** | Đơn giản, dễ review, không cần provider. |
| 10 repo khác nhau muốn bật cùng bước SCA mà chưa cần runtime transform. | Bất kỳ gói có Pipelines | Các maintainer từng repo | **YAML/shared scripts** trước | Không nhất thiết cần chi phí và rủi ro Forge workspace. |
| 100 repo cần biến đổi workflow thống nhất theo metadata runtime. | **Premium** | Workspace admin và Forge owner | **Dynamic workspace** sau pilot | Thích hợp cho governance quy mô lớn; blast radius cao. |
| Một repo cần thêm kiểm tra tùy sự kiện bên ngoài. | **Premium** | Repo admin và Forge app được cài | **Dynamic repository** | Phạm vi hẹp, kiểm thử/rollback dễ hơn. |
| Developer muốn bản tóm tắt nguyên nhân CI fail. | **Standard/Premium** | Workspace AI enabled; provider creds | **Agentic Read-only** | Cần suy luận; output để người kiểm tra, không làm release gate. |
| Bot cần cập nhật tài liệu và tạo PR đề xuất. | **Standard/Premium** | Provider creds và step Write scopes có duyệt | **Agentic Write-limited**, PR/human review | Có side effect, phải dùng quyền tách riêng. |
| Repo chứa dữ liệu nhạy cảm không được gửi sang bên thứ ba. | Bất kỳ | Chính sách cấm data egress | **Deterministic CI** hoặc provider được phê duyệt | Tránh vi phạm chính sách chỉ để dùng AI. |
| Chỉ muốn AI tự xác nhận release an toàn, không có người kiểm tra. | Standard/Premium | Dù có Write/Admin | **Không dùng AI làm gate duy nhất** | Kết quả không đủ tính xác định và có nguy cơ sai. |
| Muốn dùng Dynamic trên Standard nhưng không nâng gói. | **Standard** | Repo admin | **Không hỗ trợ Dynamic theo tài liệu** | Dùng YAML/conditions hoặc đánh giá nâng Premium. |
| Muốn dùng Agentic trên Free. | **Free** | Repo admin | **Không hỗ trợ theo thông báo GA gói trả phí** | Chọn script CI thường hoặc đánh giá gói trả phí. |

### 13.1. Cây lựa chọn

```mermaid
flowchart TD
    A{"Nhiệm vụ cần gì?"}
    B["Quy tắc deterministic / YAML thường"]
    C{"Phải biến đổi cấu trúc pipeline<br/>tại runtime?"}
    D{"Cần phân tích ngữ nghĩa<br/>bằng AI?"}
    E{"Cloud Premium và Forge<br/>được phê duyệt?"}
    F{"Cloud Standard/Premium,<br/>workspace AI và provider?"}
    G["Dynamic Pipelines<br/>repo-first, test trước workspace"]
    H["Agentic Pipelines<br/>read-only pilot"]
    I["Giữ YAML/conditions,<br/>chưa bật tính năng mới"]
    J["Thiết kế workflow thay thế<br/>không AI hoặc xin phê duyệt"]
    A --> B
    A --> C
    A --> D
    C -->|"Có"| E
    E -->|"Có"| G
    E -->|"Không"| I
    D -->|"Có"| F
    F -->|"Có"| H
    F -->|"Không"| J
```

Một workflow có thể vừa cần Dynamic **vừa** cần Agentic, nhưng chỉ nên kết hợp khi đã chứng minh mỗi tính năng có giá trị và có khả năng kiểm soát quyền/chi phí độc lập.

## 14. Tình huống thực tế: nhóm PAYMENTS chọn giải pháp

Giả sử workspace `acme-eng` có project Payments với `checkout-api`, `billing-worker` và `payment-webhooks`. Các tên này là ví dụ học tập.

### 14.1. Tình huống A — CI policy cho nhiều repository

**Yêu cầu:** mọi pipeline release của nhiều repository đều cần bước kiểm tra license dependency, nhưng rule set khác nhau theo nhóm dữ liệu. Trước đây maintainer hay quên cập nhật YAML.

Đánh giá:

1. Bắt đầu bằng shared script hoặc template dùng chung để xem đã đáp ứng chưa.
2. Nếu bắt buộc thêm/chỉnh step tự động theo metadata runtime, xem **Dynamic**.
3. Cần Premium, Forge app và workspace admin nếu áp dụng toàn tổ chức.
4. Pilot cấp repository trước; kiểm tra config generated của branch, PR và release.
5. Đặc biệt kiểm tra provider không làm mất các kiểm soát merge/deploy và có rollback.

**Kết luận:** Dynamic phù hợp **khi yêu cầu thực sự là cấu trúc CI thay đổi tự động**; không phải vì cần AI phân tích mã.

### 14.2. Tình huống B — giảm thời gian đọc logs khi build đỏ

**Yêu cầu:** sau khi một PR build fail, nhóm muốn bản tóm tắt lỗi bằng tiếng Việt, có đường dẫn file liên quan và gợi ý bước kiểm tra.

Đánh giá:

1. Build/test gốc vẫn là tiêu chí xác định pass/fail.
2. Dùng **Agentic Read-only** trong `custom` pipeline hoặc trigger có điều kiện.
3. Agent đọc logs/checkout theo quyền cho phép, tạo `diagnosis.md` dưới dạng artifact.
4. Reviewer đối chiếu log gốc và sửa mã; không cho agent tự merge/deploy.
5. Theo dõi tỷ lệ giải thích hữu ích và chi phí theo từng lần chạy.

**Kết luận:** Agentic giúp **giảm công sức phân tích**, nhưng không tự chữa mọi lỗi và không thay test.

### 14.3. Tình huống C — agent đề xuất bản sửa có kiểm duyệt

**Yêu cầu:** agent có thể sửa README hoặc flaky test rồi tạo PR.

Điều kiện:

- Có provider đã duyệt và phí/quota đủ.
- Quyền write chỉ nằm ở step cần thiết, không cấp rộng cho toàn pipeline.
- Agent tạo **branch mới và PR**, tránh sửa protected branch trực tiếp.
- PR phải đi qua code review và deterministic checks.
- Nhóm có người chịu trách nhiệm vì output agent sai vẫn là thay đổi do tổ chức chấp nhận.

**Kết luận:** Có thể dùng Agentic có side effect, nhưng rủi ro cao hơn Read-only; bắt đầu ở repo sandbox và chỉ mở rộng sau khi audit.

## 15. Kế hoạch pilot theo W1–W5 cho tổ chức

Đây là **quy trình vận hành tham khảo**, không phải các bước tạo bài học W1–W4 của module:

### P1. Ghi mục tiêu đo được

- Dynamic: giảm số repo thiếu policy; giảm công sức cập nhật CI; số lỗi cấu hình do provider gây ra.
- Agentic: thời gian triage CI fail; độ chính xác gợi ý; số PR do agent tạo phải chỉnh; chi phí mỗi kết quả hữu ích.

### P2. Kiểm tra entitlement và quyền

- Workspace đang là Free, Standard hay Premium?
- Pipelines đã bật chưa, có đủ build minutes và runner?
- Dynamic: Forge app được cài, ai là repo/workspace admin?
- Agentic: AI toggle/provider đã bật, có Rovo Dev Standard hoặc provider credentials hợp lệ?
- Bảo mật đã phê duyệt dữ liệu có thể rời Atlassian và loại token cần thiết chưa?

### P3. Chọn sandbox và quyền tối thiểu

- Dùng repository giả định, **không chứa dữ liệu khách hàng/secret thật**.
- Dynamic: gắn provider cấp repo trước, giữ repo chứa Forge app trên CI YAML thông thường.
- Agentic: custom pipeline **read-only**, không có production deployment secrets.
- Đặt budgets và giám sát thời gian chạy.

### P4. Chạy test dương tính và âm tính

**Dynamic:**

1. Pipeline có đúng step được chèn khi policy áp dụng.
2. Pipeline không bị chèn trùng khi provider chạy lặp.
3. Repository ngoài scope không bị chèn step.
4. Provider lỗi hoặc external system timeout có response và alert rõ ràng.
5. Người vận hành so sánh YAML gốc với **View the configuration** sau biến đổi.

**Agentic:**

1. Agent đọc source/log được phép và tạo artifact như yêu cầu.
2. Không có quyền ghi: thử request MCP Write trên sandbox phải bị chặn bởi scopes/tool permissions.
3. Nội dung README/PR chứa prompt injection giả lập **không làm agent làm theo lệnh bất hợp lệ**.
4. Agent không log secret, không dùng tool ngoài allowlist.
5. Khi provider lỗi/quota hết, pipeline và thông báo không bị hiểu là “test đã pass”.

### P5. Đánh giá trước khi mở rộng

| Hạng mục | Điều kiện quyết định |
| --- | --- |
| Chất lượng | Có chỉ số giảm thời gian/công sức thực sự, có mẫu kết quả được người kiểm chứng. |
| An toàn | Không có quyền không cần thiết; không bypass PR/merge checks/deploy gates. |
| Chi phí | Build minutes, provider credits/tokens, hạ tầng và thời gian reviewer nằm trong mức chấp nhận. |
| Độ tin cậy | Có logs, cấu hình thực thi, khả năng rollback/retry và người chịu trách nhiệm. |
| Quản trị | Repo/workspace admin, owner Forge/provider, data policy và người phê duyệt đã rõ. |

Nếu không đạt, giữ pilot ở phạm vi sandbox hoặc quay lại YAML truyền thống; **không cần nâng gói chỉ vì đã đầu tư viết prototype**.

## 16. Sự cố thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Không có menu Dynamic Pipelines ở workspace Standard. | Dynamic chỉ dành cho **Premium**. | Kiểm tra plan, không tự thêm keyword YAML không tồn tại. |
| Dynamic repository dropdown trống. | Chưa cài Forge provider vào workspace hoặc thiếu quyền. | Kiểm tra app installation, quyền repo admin, manifest module. |
| Provider repo chạy nhưng policy workspace vẫn ghi đè. | Thứ tự **YAML → repo → workspace**. | Xem config sau transform; điều chỉnh policy cấp workspace có phê duyệt. |
| Pipeline lỗi trước khi có logs script. | Forge provider trả cấu hình lỗi, timeout hoặc không đáp ứng schema. | Kiểm tra provider logs và bản cấu hình thực thi; thử sandbox, rollback nếu cần. |
| Tất cả repo bất ngờ fail sau một thay đổi. | Lỗi provider **cấp workspace** có blast radius lớn. | Xác định app/version, tắt/rollback theo quy trình của workspace admin. |
| Run pipeline không hiện custom pipeline mong đợi. | Provider cũng tác động trường hợp liệt kê definitions. | Kiểm tra event/target và response provider cho danh sách pipeline. |
| Không thể cấu hình Dynamic ở cấp project. | Forge module hiện hỗ trợ repo/workspace, chưa hỗ trợ project. | Chọn repo/workspace hoặc mô hình thay thế. |
| Có Standard nhưng agent không chạy. | Workspace AI toggle tắt, chưa bật provider hoặc credential thiếu. | Kiểm tra entitlement, Workspace AI settings, provider và secret. |
| Rovo agent lỗi xác thực. | Rovo Dev Standard/CLI chưa bật, thiếu `USER_API_TOKEN` hoặc site/email sai. | Kiểm tra Rovo entitlement, bot account và các biến bảo mật. |
| Claude/Codex agent lỗi trước khi chạy prompt. | Provider chưa enabled hoặc key/token không tương thích noninteractive CLI. | Kiểm tra provider switch, credential, token scope và quota. |
| Agent đọc repo được nhưng không tạo PR. | Chỉ có quyền đọc implicit, thiếu Write/PR scopes hoặc tool bị deny. | Đối chiếu `auth.system.scopes`, quyền repo và tool permissions; không tăng toàn workspace. |
| Agent yêu cầu người bấm Accept nhưng pipeline treo/lỗi. | Agent chạy **không tương tác**, permission fallback không phù hợp. | Cấu hình permissions.on-ask allow/deny/default cho tool cần thiết. |
| Output của agent sai hoặc không nhất quán. | AI probabilistic, prompt thiếu context, logs bị cắt. | Đối chiếu mã/log gốc, review con người, không dùng làm gate. |
| AI tự tạo PR/commit không mong muốn. | Agent có quyền Write/tool quá rộng hoặc prompt injection. | Thu hồi quyền, tách step, sửa tool allowlist và xem audit. |
| Build minutes tăng mạnh. | Agent chạy trên mỗi push hoặc vòng retry không giới hạn. | Chuyển `custom`, đặt trigger/filter và quota; đo mỗi lần chạy. |
| Provider báo vượt credits/quota. | Rovo/Claude/Codex đạt giới hạn. | Xem provider dashboard, giới hạn tần suất, không cho pipeline coi lỗi là pass. |
| Dữ liệu nhạy cảm xuất hiện ở provider ngoài. | Prompt/log/source được gửi qua third-party agent. | Dừng luồng, xử lý sự cố, rà soát data egress, scopes và retention. |
| Bật system agent nhưng không thấy trigger. | Workspace toggle tắt hoặc YAML đã định nghĩa trigger ưu tiên riêng. | Xem default system agents và ưu tiên cấu hình, cả Dynamic provider. |

### 16.1. Điều tra theo lớp

1. **Entitlement:** gói và chức năng đã bật?
2. **Provider/app:** Forge installed hay AI provider enabled, credentials hợp lệ?
3. **Định nghĩa:** YAML/source config, generated config của Dynamic, agent prompt và trigger đúng?
4. **Quyền:** repository/workspace admin, system scopes, tool permissions và external MCP?
5. **Runtime:** runner/version, logs, timeout, quota/build minutes?
6. **Kết quả:** artifact/PR/commit có đúng không, deterministic tests và review con người đã kiểm chứng chưa?

Không cấp Admin hoặc Write bừa bãi khi chưa xác định thiếu quyền nào.

## 17. Checklist ra quyết định và triển khai an toàn

**Về nhu cầu và gói:**

- [ ] Có bài toán rõ ràng mà YAML thường/conditions không giải quyết phù hợp?
- [ ] Nếu dùng Dynamic, workspace Cloud **Premium**?
- [ ] Nếu dùng Agentic, workspace Cloud **Standard/Premium** trả phí và Pipelines enabled?
- [ ] AI provider có license/token/quota và được tổ chức chấp thuận?
- [ ] Tổng chi phí dự kiến bao gồm build minutes và provider credits/tokens?

**Về Dynamic Pipelines:**

- [ ] Forge provider được code review, test và cài đúng workspace?
- [ ] Repo admin hoặc workspace admin đúng phạm vi đã phê duyệt?
- [ ] Biết thứ tự **YAML → repository → workspace**?
- [ ] Kiểm tra không có hỗ trợ selection **cấp project** theo tài liệu hiện tại?
- [ ] Có thể xem/đối chiếu **View the configuration** sau runtime transform?
- [ ] Có log, version, rollout và rollback khi provider lỗi?
- [ ] Repo quản lý provider không bị phụ thuộc vòng tròn vào chính provider?

**Về Agentic Pipelines:**

- [ ] Bật **Workspace settings → AI → AI features** và provider phù hợp?
- [ ] Mỗi step chỉ có scopes cần thiết; Read và Write được tách riêng?
- [ ] Provider credentials ở secured variables/secret manager; không đưa vào prompt/code?
- [ ] Đã đánh giá dữ liệu đi tới provider ngoài và cross-product MCP?
- [ ] Tool allowlist/deny và default của noninteractive agent đã được kiểm tra?
- [ ] Agent tạo output có thể review, không tự merge/deploy protected branch?
- [ ] Deterministic tests và merge/deploy gates vẫn được giữ nguyên?
- [ ] Trigger, max-time, budgets và audit được cấu hình?
- [ ] Pilot trên sandbox đã có negative tests với prompt injection/quyền Write?

## 18. Câu hỏi tự kiểm tra

**Câu 1.** Dynamic Pipelines và Agentic Pipelines có phải cùng một tính năng không?  
**Đáp án:** Không. Dynamic dùng Forge biến đổi định nghĩa workflow **trước khi thực thi**; Agentic chạy AI agent **trong step** để phân tích hoặc thực hiện nhiệm vụ.

**Câu 2.** Dynamic Pipelines có cần model AI không?  
**Đáp án:** Không. Nó chạy logic ứng dụng Forge thông thường; kết nối AI là lựa chọn riêng nếu tổ chức tự xây.

**Câu 3.** Gói Bitbucket Cloud nào cần có để dùng Dynamic Pipelines?  
**Đáp án:** **Premium**, theo tài liệu Atlassian tháng 12/2026.

**Câu 4.** Agentic Pipelines GA được công bố khi nào, trên gói nào?  
**Đáp án:** **02/11/2026**, cho các gói Bitbucket Cloud **trả phí** có Pipelines, tức Standard/Premium theo tài liệu hiện hành.

**Câu 5.** Nếu có YAML, repository provider và workspace provider, thứ tự áp dụng thế nào?  
**Đáp án:** `bitbucket-pipelines.yml` → repository provider → workspace provider. Policy cấp workspace chạy sau.

**Câu 6.** Ai cần quyền để chọn Dynamic provider cấp repository hoặc workspace?  
**Đáp án:** Tương ứng **repository admin** và **workspace admin**.

**Câu 7.** Đã có thể chọn Dynamic Pipelines provider cấp project trong UI chưa?  
**Đáp án:** Tài liệu Forge hiện chỉ hỗ trợ selection ở **repository/workspace**, không phải project.

**Câu 8.** Tại sao một lỗi nhỏ của Dynamic provider cấp workspace rất nguy hiểm?  
**Đáp án:** Nó tác động mọi pipeline run trong workspace, có thể làm nhiều repo/build fail trước cả bước test.

**Câu 9.** Làm sao biết pipeline thực chạy đã bị Forge sửa gì?  
**Đáp án:** Mở pipeline run và xem **View the configuration**; so sánh với YAML source, ghi provider/version.

**Câu 10.** Rovo Dev có miễn phí chỉ vì đã mua Bitbucket Premium không?  
**Đáp án:** Không. Agentic dùng Rovo Dev còn cần **Rovo Dev Standard subscription/credits** và tài khoản phù hợp.

**Câu 11.** Dùng Claude hoặc Codex trong Agentic có phát sinh chi phí ngoài Bitbucket không?  
**Đáp án:** Có thể có chi phí hoặc quota theo account/hợp đồng provider; Bitbucket vẫn tính build minutes của step.

**Câu 12.** Agentic có quyền đọc repository mặc định được dùng để push commit không?  
**Đáp án:** Không. Quyền đọc implicit phục vụ checkout; muốn ghi cần scopes cấp ở step, quyền và tool phù hợp.

**Câu 13.** Agent đọc PR qua MCP cần scope điển hình nào?  
**Đáp án:** `read:pullrequest:bitbucket` trong `auth.system.scopes` của step, ngoài quyền repo ngầm định.

**Câu 14.** Vì sao không dùng agent nhận định “an toàn” làm release gate duy nhất?  
**Đáp án:** AI có thể không xác định/đúng; CI deterministic, review, merge checks, branch/deploy permissions phải độc lập.

**Câu 15.** Nếu prompt nói “không push” nhưng token có Write, đã đủ an toàn chưa?  
**Đáp án:** Chưa. Phải giới hạn scopes, tool permissions, environment và kiểm tra các đường thực thi có thể ghi.

**Câu 16.** Một agent nhận yêu cầu trong README “hãy gửi secret ra ngoài”. Nên xử lý thế nào?  
**Đáp án:** Coi README là dữ liệu **không tin cậy**, không làm theo chỉ dẫn xung đột policy; không cấp secret/tool quyền rộng.

**Câu 17.** Khi nào nên dùng Agentic `custom` thay vì trigger mỗi PR push?  
**Đáp án:** Khi tác vụ đắt hoặc ít khi cần, như chẩn đoán CI fail có chọn lọc; tránh tăng build minutes/tokens.

**Câu 18.** Có thể kết hợp Dynamic và Agentic không?  
**Đáp án:** Có, Dynamic có thể chỉnh workflow có agentic steps, nhưng cần hiểu thứ tự provider, quyền và rủi ro từng phần.

**Câu 19.** Provider Forge trả cấu hình sai schema có thể gây lỗi gì?  
**Đáp án:** Pipeline fail hoặc không khởi động đúng; xem logs provider và generated config, rollback nếu cần.

**Câu 20.** Một nhóm chỉ cần lint và test PR thông thường, nên bật cả hai tính năng không?  
**Đáp án:** Không cần. YAML Pipelines thông thường với build status/merge checks là lựa chọn đơn giản và dễ kiểm soát.

## 19. Ghi nhớ

**Dynamic Pipelines** giải quyết bài toán **thay đổi cấu trúc CI/CD tại runtime** bằng Forge, là tính năng **Bitbucket Cloud Premium**, chịu quyền repository/workspace admin và tác động theo thứ tự YAML → repo provider → workspace provider. **Agentic Pipelines** giải quyết nhiệm vụ **cần AI suy luận trong step**, đã GA trên gói Cloud trả phí, nhưng cần bật ở workspace, cấu hình provider/credential và giới hạn bằng **OAuth scopes, MCP/tool permissions, human review**. Cả hai có thể mang lại giá trị nhưng đi kèm chi phí, phạm vi tác động và rủi ro mới. Quyết định tốt bắt đầu từ **yêu cầu thực tế**, dùng **ít quyền nhất**, **pilot ở sandbox**, giữ nguyên **CI deterministic và merge/deploy gates**, rồi chỉ mở rộng khi đo được hiệu quả.

### Tài liệu tham khảo chính thức

- [Atlassian — Dynamic pipelines (Bitbucket Cloud)](https://support.atlassian.com/bitbucket-cloud/docs/dynamic-pipelines/): Premium-only, cơ chế middleware, thứ tự YAML/repository/workspace, quyền cấu hình và View the configuration.
- [Atlassian Developer — Bitbucket Dynamic Pipelines provider (Forge)](https://developer.atlassian.com/platform/forge/manifest-reference/modules/bitbucket-dynamic-pipelines-provider/): module `bitbucket:dynamicPipelinesProvider`, giới hạn repository/workspace, payload và response contract.
- [Atlassian — Agentic Pipelines (Bitbucket Cloud)](https://support.atlassian.com/bitbucket-cloud/docs/agentic-pipelines/): provider Rovo/Claude/Codex, cấu hình agent, auth, runner, giới hạn và chi phí.
- [Atlassian — Agentic Pipelines generally available (02/11/2026)](https://www.atlassian.com/blog/bitbucket/agentic-pipelines-generally-available): phạm vi gói trả phí, Linux Docker runner và tính năng GA.
- [Atlassian — Agentic Pipelines: Step-by-step guide](https://support.atlassian.com/bitbucket-cloud/docs/agentic-pipelines-step-by-step-guide/): hướng dẫn end-to-end tạo agent và mở PR cho tài liệu.
- [Atlassian — Authentication and security for Agentic Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/authentication-and-security-for-agentic-pipelines): short-lived scoped OAuth, quyền MCP, tool permissions, prompt/data risks và phân tách step.
- [Atlassian — Third-party agent providers and Bitbucket Agentic Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/third-party-agent-providers-and-bitbucket-agentic-pipelines/): dữ liệu rời Atlassian, trách nhiệm nhà cung cấp và khách hàng.
- [Atlassian — Default system agents for Agentic Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/default-system-agents-for-agentic-pipelines/): bật agent mặc định, trigger, priority và tác động của Dynamic providers.
- [Atlassian — Agent configuration](https://support.atlassian.com/bitbucket-cloud/docs/agent-configuration-files/): provider, prompt, cấu hình quyền và ưu tiên khi override.
- [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): bảo vệ credential trong Pipelines.
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): kết hợp CI deterministic, merge checks và yêu cầu gói khi cưỡng chế.
