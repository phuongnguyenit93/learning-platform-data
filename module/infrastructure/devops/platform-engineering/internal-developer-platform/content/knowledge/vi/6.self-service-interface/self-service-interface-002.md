# Thiết kế trải nghiệm nhất quán giữa các kênh sử dụng

Developer có thể tương tác với Internal Developer Platform (IDP) qua nhiều kênh: developer portal, command-line interface (CLI), IDE, API, pipeline CI/CD hoặc workflow GitOps. Mỗi kênh xuất hiện ở một thời điểm khác nhau trong công việc. Portal phù hợp để khám phá năng lực và xem tổng quan; CLI hữu ích khi cần thao tác nhanh hoặc tự động hóa; IDE đưa hướng dẫn và hành động tới gần mã nguồn; API cho phép tích hợp vào hệ thống khác; CI/CD và GitOps hỗ trợ các quy trình lặp lại.

Nếu mỗi kênh được xây dựng như một sản phẩm độc lập, developer sẽ gặp những khác biệt khó hiểu: cùng một yêu cầu nhưng tên trường khác nhau, trạng thái không đồng nhất, quyền truy cập khác nhau, thông báo lỗi không thể đối chiếu hoặc kết quả hiển thị ở kênh này nhưng không tìm thấy ở kênh khác. Nhóm nền tảng cũng phải duy trì nhiều cách thực thi cùng một nghiệp vụ, làm tăng chi phí và rủi ro.

Thiết kế trải nghiệm nhất quán nghĩa là developer nhận được cùng một mô hình năng lực, quy tắc, trạng thái và kết quả khi sử dụng các kênh khác nhau. Mỗi kênh vẫn có thể trình bày và tương tác theo cách phù hợp với ngữ cảnh của nó. Portal có thể hướng dẫn từng bước, CLI có thể hỗ trợ lệnh ngắn gọn, API có thể cung cấp hợp đồng máy đọc được và IDE có thể gợi ý ngay trong lúc viết mã. Sự nhất quán nằm ở hành vi của nền tảng và cách người dùng hiểu kết quả, không nằm ở việc mọi giao diện phải giống hệt nhau.

## Mục tiêu và nguyên tắc thiết kế

Một trải nghiệm self-service đa kênh cần giúp developer:

- khám phá được năng lực và điều kiện sử dụng ở nơi họ đang làm việc;
- thực hiện cùng một nghiệp vụ với tham số, quy tắc và kết quả nhất quán;
- biết danh tính nào đang được dùng và hành động có được phép hay không;
- theo dõi tiến trình của công việc dài hạn dù bắt đầu từ kênh nào;
- hiểu lỗi, biết bước khắc phục và có thể tiếp tục mà không tạo thao tác trùng;
- chuyển kênh khi cần mà không mất ngữ cảnh, định danh hoặc lịch sử công việc.

Các nguyên tắc cốt lõi:

1. **Một năng lực nền tảng, nhiều cách tiếp cận.** Các kênh gọi cùng một hợp đồng nghiệp vụ và cùng quy tắc xử lý.
2. **Ngôn ngữ và trạng thái thống nhất.** Tên operation, resource, trạng thái, lỗi và kết quả có cùng ý nghĩa ở mọi kênh.
3. **Thiết kế theo ngữ cảnh.** Mỗi kênh tối ưu cho công việc và mức độ tự động hóa khác nhau.
4. **Danh tính và policy nhất quán.** Quyền được quyết định ở lớp nền tảng theo principal, resource và action; không phụ thuộc vào việc người dùng bấm nút hay chạy lệnh.
5. **Theo dõi xuyên suốt.** Một job hoặc resource có định danh ổn định, liên kết được log, event và kết quả giữa các kênh.
6. **Tương thích và có thể tiến hóa.** Thay đổi API, CLI và schema có phiên bản, thời gian chuyển đổi và hướng dẫn rõ.

## Các kênh sử dụng và ngữ cảnh phù hợp

Không phải mọi thao tác đều cần xuất hiện ở mọi kênh. Hãy bắt đầu từ nhiệm vụ của developer, sau đó chọn kênh làm nhiệm vụ đó thuận tiện và an toàn nhất.

| Kênh | Công việc phù hợp | Trải nghiệm cần ưu tiên |
| --- | --- | --- |
| Developer portal | Khám phá service catalog, template, tài liệu, quyền và trạng thái tổng quan | Tìm kiếm, hướng dẫn, biểu mẫu rõ ràng, giải thích policy, liên kết tới resource |
| CLI | Tạo resource, kiểm tra trạng thái, xem log và tự động hóa thao tác lặp lại | Cú pháp dự đoán được, trợ giúp, output dễ đọc và chế độ JSON cho script |
| IDE extension | Tạo hoặc liên kết service trong lúc phát triển, xem thông tin owner và template | Ngữ cảnh repository, gợi ý phù hợp, thao tác ít gián đoạn và phản hồi tại chỗ |
| Platform API | Tích hợp portal, CLI, IDE, automation và hệ thống nội bộ | Schema ổn định, xác thực rõ ràng, error model nhất quán và tài liệu máy đọc được |
| CI/CD | Thực hiện kiểm tra, build, deploy và tạo môi trường theo pipeline | Kết quả có cấu trúc, credential theo workload, retry an toàn và trace liên kết |
| GitOps | Khai báo desired state, review thay đổi và đồng bộ tài nguyên | Diff rõ, trạng thái reconciliation, policy feedback và lịch sử thay đổi |
| Chat hoặc workflow assistant | Tra cứu hướng dẫn, giải thích trạng thái hoặc khởi tạo yêu cầu có kiểm soát | Xác nhận rõ hành động, hiển thị nguồn dữ liệu, quyền và liên kết tới job/resource |

Chat hoặc assistant có thể giúp khám phá và điều hướng, nhưng không nên trở thành một kênh bí mật có quyền rộng hơn các kênh khác. Nếu một hành động tạo tài nguyên cần xác nhận, kiểm tra policy hoặc approval, yêu cầu đó vẫn áp dụng khi được khởi tạo từ chat.

### Bản đồ nhiệm vụ theo kênh

Ví dụ, một developer cần tạo service HTTP mới:

| Bước | Portal | CLI | IDE | API / CI/CD |
| --- | --- | --- | --- | --- |
| Khám phá | Tìm template và đọc yêu cầu | `platform template list` | Gợi ý template theo loại project | Catalog API hoặc pipeline đọc metadata |
| Cấu hình | Form có mô tả và validation | Flags hoặc file cấu hình | Wizard trong workspace | JSON/YAML theo schema |
| Gửi yêu cầu | Nút tạo service | `platform service create` | Action tạo service | `POST /services` |
| Theo dõi | Trang job và timeline | `platform job get` / `watch` | Panel trạng thái | `GET /jobs/{id}` hoặc event |
| Nhận kết quả | Liên kết repository và môi trường | URL hoặc JSON output | Mở repository hoặc dashboard | Artifact và output có cấu trúc |

Người dùng có thể bắt đầu trên portal, tiếp tục theo dõi bằng CLI hoặc nhận liên kết kết quả trong IDE. Các bước không cần lặp lại chỉ vì họ đổi kênh.

## Tách trải nghiệm kênh khỏi logic nghiệp vụ

Kiến trúc đa kênh nên đặt hợp đồng nền tảng và logic nghiệp vụ ở lớp dùng chung. Mỗi kênh chịu trách nhiệm trình bày, thu thập đầu vào và hiển thị kết quả theo ngữ cảnh. Nền tảng chịu trách nhiệm xác thực, phân quyền, validation, policy, orchestration, trạng thái và gọi hệ thống đích.

```mermaid
flowchart TB
    subgraph Channels[Kenh tuong tac]
      P[Developer Portal]
      C[CLI]
      I[IDE Extension]
      A[Automation / CI-CD]
      G[GitOps Controller]
    end
    subgraph Platform[Hop dong va logic dung chung]
      API[Platform API]
      ID[Identity and Authorization]
      POL[Validation and Policy]
      WF[Workflow and Job Service]
      CAT[Catalog and Resource Model]
      EVT[Events and Audit]
    end
    subgraph Targets[He thong dich]
      SCM[Source Control]
      K8S[Compute and Kubernetes]
      DB[Database and Storage]
      OBS[Observability]
    end
    P --> API
    C --> API
    I --> API
    A --> API
    G --> API
    API --> ID
    API --> POL
    API --> CAT
    API --> WF
    WF --> SCM
    WF --> K8S
    WF --> DB
    WF --> OBS
    ID --> EVT
    POL --> EVT
    WF --> EVT
```

Các kênh không nên tự triển khai một bản sao của business rule. Ví dụ, nếu portal tự kiểm tra quota nhưng CLI không kiểm tra, hai người dùng có thể nhận kết quả khác nhau. Quy tắc quota cần được thực thi ở lớp API hoặc service nghiệp vụ; kênh có thể hiển thị quota còn lại trước khi gửi để cải thiện trải nghiệm.

Tương tự, không để mỗi kênh tự quyết định trạng thái job. Job service là nguồn dữ liệu chuẩn. Portal, CLI và IDE chỉ chuyển trạng thái chuẩn thành cách trình bày phù hợp.

## Xây dựng hợp đồng nghiệp vụ chung

Hợp đồng nền tảng cần mô tả operation, resource, input, output, trạng thái, lỗi, quyền và các cam kết tương thích. Nó là nền tảng để portal, CLI, IDE và automation hoạt động giống nhau.

### Dùng tên và khái niệm ổn định

Một khái niệm nên có một tên chuẩn trong API và tài liệu. Ví dụ, nếu nền tảng dùng `service`, không nên để portal gọi là “application”, CLI gọi là “component” và API gọi là “workload” khi cả ba cùng chỉ một thực thể. Nếu các khái niệm thực sự khác nhau, hãy định nghĩa mối quan hệ rõ ràng.

Nên thống nhất:

- tên resource và operation;
- trường bắt buộc, trường tùy chọn, giá trị mặc định và đơn vị đo;
- quy tắc đặt tên và định danh;
- mô hình owner, project, environment và resource scope;
- trạng thái và điều kiện chuyển trạng thái;
- mã lỗi và hướng dẫn khắc phục;
- quyền cần có và cách yêu cầu quyền;
- thời hạn, giới hạn quota và hành vi retry.

### Ví dụ hợp đồng tạo service

Một API minh họa có thể nhận cùng schema đầu vào bất kể request đến từ portal, CLI hay pipeline:

```http
POST /v1/services
Authorization: Bearer <access-token>
Idempotency-Key: 2d5a8b4e-...
Content-Type: application/json
```

```json
{
  "name": "ledger-api",
  "project": "payments",
  "template": {
    "id": "http-service",
    "version": "3.2.1"
  },
  "environment": "development",
  "parameters": {
    "runtime": "java",
    "owner_team": "payments-platform"
  }
}
```

Nếu yêu cầu được ghi nhận bền vững, API có thể trả `202 Accepted` cùng định danh job:

```http
HTTP/1.1 202 Accepted
Location: /v1/jobs/job_01JABCDEF
```

```json
{
  "job_id": "job_01JABCDEF",
  "status": "QUEUED",
  "status_url": "/v1/jobs/job_01JABCDEF",
  "resource_url": null
}
```

Đây là hợp đồng minh họa, không phải endpoint bắt buộc của mọi IDP. Điều quan trọng là các kênh hiểu cùng một ý nghĩa: `202` xác nhận nền tảng đã nhận yêu cầu để xử lý; nó chưa khẳng định service đã được tạo xong.

### Ví dụ cùng operation qua ba kênh

Portal gửi payload tương đương khi người dùng hoàn tất form. CLI có thể cung cấp lệnh:

```bash
platform service create \
  --name ledger-api \
  --project payments \
  --template http-service@3.2.1 \
  --environment development
```

Để automation sử dụng an toàn, CLI nên hỗ trợ output JSON:

```bash
platform service create \
  --name ledger-api \
  --project payments \
  --template http-service@3.2.1 \
  --environment development \
  --output json
```

```json
{
  "job_id": "job_01JABCDEF",
  "status": "QUEUED",
  "status_url": "/v1/jobs/job_01JABCDEF"
}
```

CLI có thể hỏi xác nhận trước khi tạo resource production hoặc khi tham số có chi phí. Trong chế độ automation, hành vi xác nhận cần được kiểm soát rõ bằng flags và policy; không được tự bỏ qua guardrail chỉ vì lệnh chạy trong pipeline.

## Trạng thái, tiến trình và kết quả nhất quán

Các thao tác provisioning và deployment thường kéo dài hơn một request HTTP. Vì vậy, các kênh cần chia sẻ cùng mô hình job và resource lifecycle.

Một state model minh họa:

| Trạng thái chuẩn | Ý nghĩa | Gợi ý hiển thị |
| --- | --- | --- |
| `QUEUED` | Đã nhận và đang chờ xử lý | Đã tiếp nhận, đang chờ worker |
| `RUNNING` | Worker đang thực hiện | Đang tạo repository / cấp tài nguyên / triển khai |
| `RETRY_WAIT` | Đang chờ thử lại sau lỗi tạm thời | Đang thử lại; hiển thị lý do đã chuẩn hóa |
| `CANCEL_REQUESTED` | Đã nhận yêu cầu hủy, chưa xác nhận dừng | Đang xử lý yêu cầu hủy |
| `SUCCEEDED` | Các bước bắt buộc đã hoàn tất | Hoàn tất, kèm resource URL và kết quả |
| `FAILED` | Không thể hoàn tất theo chính sách retry | Thất bại, mã lỗi và hướng xử lý |
| `CANCELLED` | Công việc đã dừng | Đã hủy, nêu tác động còn lại nếu có |
| `EXPIRED` | Job đã quá hạn | Hết hạn, chỉ rõ cần gửi yêu cầu mới hay liên hệ hỗ trợ |

Portal có thể hiển thị timeline trực quan. CLI có thể in trạng thái từng dòng hoặc dùng `--watch`. API trả trạng thái có cấu trúc. IDE có thể hiển thị notification và liên kết đến job. Dù cách trình bày khác nhau, trạng thái và thời điểm chuyển tiếp phải đến từ cùng nguồn dữ liệu.

Không nên để mỗi kênh tự đặt thêm trạng thái riêng có vẻ giống trạng thái nghiệp vụ. Nếu cần trạng thái giao diện như “đang tải”, “đang đồng bộ dữ liệu” hoặc “đã đọc kết quả”, hãy phân biệt rõ đó là trạng thái trình bày, không phải trạng thái job chuẩn.

### Theo dõi job và chuyển kênh

Một job cần có ID ổn định, `status_url`, thời gian tạo, operation, resource scope, trạng thái hiện tại và kết quả được phép xem. Developer bắt đầu trên portal có thể sao chép job ID và dùng CLI:

```bash
platform job get job_01JABCDEF
platform job watch job_01JABCDEF
platform job logs job_01JABCDEF --follow
```

CLI không cần biết portal đã hiển thị trang nào. Nó chỉ cần định danh và hợp đồng job chuẩn. Ngược lại, portal có thể mở trực tiếp trang job từ một liên kết được tạo trong output của CLI hoặc pipeline.

Các kênh cần xử lý timeout và mất kết nối hợp lý. Nếu lệnh CLI bị ngắt, job có thể vẫn chạy; lần tiếp theo người dùng phải tra cứu lại bằng job ID thay vì tạo job mới. Nếu client gửi lại request do không nhận được response, `Idempotency-Key` giúp tránh tạo service trùng.

## Thiết kế lỗi và khả năng khôi phục thống nhất

Một lỗi cần được biểu diễn sao cho người dùng hiểu điều gì đã xảy ra, hành động có thể tiếp tục hay không và cần làm gì tiếp theo. Mỗi kênh có thể trình bày khác nhau nhưng phải dùng cùng mã lỗi, phân loại và thông tin khắc phục.

| Nhóm lỗi | Ví dụ | Hành vi chung |
| --- | --- | --- |
| Đầu vào không hợp lệ | Tên service sai, thiếu trường bắt buộc | Chỉ rõ trường và quy tắc; không tạo job |
| Không được phép | Người dùng không có quyền trên project | Báo thiếu quyền và hướng dẫn yêu cầu quyền phù hợp |
| Policy hoặc quota | Vượt quota hoặc vi phạm policy | Nêu policy/quota liên quan ở mức được phép tiết lộ |
| Xung đột | Tên service đã tồn tại hoặc idempotency key dùng với payload khác | Trả resource hiện có hoặc chỉ rõ xung đột |
| Tạm thời | API đích timeout, `429` hoặc `5xx` | Retry có giới hạn; hiển thị trạng thái chờ thử lại |
| Hệ thống | Nền tảng không khả dụng hoặc lỗi nội bộ | Có correlation ID, thông tin trạng thái và hướng hỗ trợ |

API có thể trả error envelope chuẩn:

```json
{
  "error": {
    "code": "QUOTA_EXCEEDED",
    "message": "Project đã dùng hết quota cho loại tài nguyên này.",
    "retryable": false,
    "correlation_id": "corr_7f31...",
    "details": {
      "resource_type": "database",
      "requested": 2,
      "available": 0
    },
    "remediation_url": "/docs/platform/quotas"
  }
}
```

Không đưa stack trace, token, tên secret hoặc thông tin nội bộ nhạy cảm vào lỗi công khai. Kênh trình bày thông báo thân thiện nhưng không được làm thay đổi ý nghĩa lỗi. Ví dụ, lỗi `QUOTA_EXCEEDED` không nên bị portal diễn giải thành lỗi mạng và hướng người dùng retry liên tục.

### Hướng dẫn khắc phục theo ngữ cảnh

Một thông báo hữu ích thường trả lời bốn câu hỏi:

1. Điều gì đã xảy ra?
2. Công việc có được tạo hoặc thực thi một phần không?
3. Người dùng có thể tự sửa, retry, hủy hay cần approval?
4. Nếu cần hỗ trợ, cần cung cấp correlation ID nào?

Khi một workflow thất bại sau khi đã tạo một phần tài nguyên, các kênh phải thể hiện đúng trạng thái và kết quả từng phần. Không khuyến khích người dùng bấm tạo lại ngay nếu có nguy cơ tạo trùng. Hãy cung cấp job ID, trạng thái và hành động an toàn tiếp theo.

## Nhất quán về danh tính, quyền và policy

Portal, CLI, IDE và pipeline có thể dùng các cơ chế xác thực khác nhau, nhưng lớp nền tảng phải xác định được principal và workload identity đáng tin cậy. Không lấy tên người dùng, project hoặc role từ tham số client rồi mặc định rằng đó là danh tính đã xác thực.

Các nguyên tắc:

- Dùng OIDC, OAuth 2.0 hoặc cơ chế workload identity phù hợp với từng loại client; ưu tiên credential ngắn hạn.
- Phân biệt user identity với workload identity của CI/CD hoặc GitOps controller.
- Kiểm tra quyền trên từng action và resource ở lớp API/service nghiệp vụ.
- Áp dụng cùng policy, quota và approval cho cùng một operation, bất kể kênh khởi tạo.
- Hỗ trợ delegation hoặc on-behalf-of chỉ khi có mô hình rõ về người yêu cầu, workload thực thi và phạm vi được ủy quyền.
- Ghi audit event gồm principal, channel, operation, resource, policy decision, thời điểm và correlation ID.
- Không để CLI lưu token lâu dài không được bảo vệ hoặc ghi credential vào shell history, log và output pipeline.

Việc biết kênh khởi tạo vẫn hữu ích cho audit và trải nghiệm, nhưng channel không thay thế quyền. Một request từ portal không mặc nhiên an toàn hơn request từ CLI; một pipeline không tự động có quyền production nếu workload identity chưa được cấp quyền đó.

## Khám phá, tài liệu và hỗ trợ nhất quán

Developer cần tìm thấy cùng một thông tin về service, template và năng lực dù đang ở portal, IDE hay terminal. Service catalog và metadata nên là nguồn chuẩn cho tên, owner, mô tả, trạng thái hỗ trợ, dependency, tài liệu, version và các liên kết liên quan.

Một trang service detail trên portal có thể hiển thị:

- mô tả và owner team;
- loại service và template được khuyến nghị;
- môi trường, dependency và trạng thái lifecycle;
- tài liệu vận hành, dashboard và repository;
- cách tạo, triển khai, nâng cấp hoặc yêu cầu hỗ trợ;
- giới hạn, policy và điều kiện sử dụng.

CLI có thể cung cấp `platform service describe ledger-api` với cùng thông tin dưới dạng bảng hoặc JSON. IDE có thể hiển thị owner và tài liệu trong workspace. Các kênh không cần sao chép toàn bộ nội dung portal; chúng cần liên kết tới nguồn chuẩn và thể hiện các thông tin thiết yếu cho nhiệm vụ hiện tại.

Tài liệu hướng dẫn nên có một nội dung gốc có thể tái sử dụng, ví dụ OpenAPI cho API, schema cho template, tài liệu Markdown hoặc docs site. Tránh duy trì ba hướng dẫn độc lập cho portal, CLI và pipeline nếu chúng mô tả cùng một quy trình. Khi một API hoặc template thay đổi, các ví dụ và tài liệu ở mọi kênh cần được cập nhật cùng vòng phát hành.

## Thiết kế khả năng tương thích và vòng đời API

Khi nhiều kênh phụ thuộc cùng một API, thay đổi hợp đồng có thể ảnh hưởng tới portal, script của developer, IDE extension và pipeline đang chạy. Vì vậy, cần quản lý version và compatibility như một phần của trải nghiệm.

Nên xác định:

- quy tắc version cho API, CLI, template và event schema;
- thay đổi nào là backward-compatible và thay đổi nào cần version mới;
- thời gian hỗ trợ phiên bản cũ và chính sách deprecation;
- cách thông báo breaking change và migration guide;
- cách phát hiện client cũ qua telemetry mà không thu thập dữ liệu quá mức;
- cách kiểm thử contract giữa server và các client được hỗ trợ.

Thêm trường tùy chọn thường ít gây ảnh hưởng hơn đổi kiểu dữ liệu hoặc đổi nghĩa trường hiện có. Nếu đổi tên operation, cần có giai đoạn hỗ trợ tên cũ và cảnh báo deprecation. Không nên âm thầm đổi default vì CLI automation có thể phụ thuộc vào hành vi cũ.

### Hỗ trợ cả người và máy

API cần output có cấu trúc để máy xử lý. CLI nên có chế độ human-readable mặc định và `--output json` cho automation. Tránh yêu cầu script phải parse câu văn, màu sắc hoặc spinner trên terminal.

Ví dụ:

```bash
# Dành cho developer đọc trực tiếp
platform job get job_01JABCDEF

# Dành cho pipeline xử lý bằng máy
platform job get job_01JABCDEF --output json
```

Exit code cũng cần ổn định và được tài liệu hóa. Không dùng exit code `0` cho một job đã được tiếp nhận nhưng sau đó thất bại nếu command được thiết kế để chờ kết quả cuối cùng. Nếu command chỉ gửi job và trả về, hãy mô tả rõ rằng exit code `0` có nghĩa request đã được chấp nhận; người dùng phải kiểm tra job state để biết kết quả thực thi.

## Khả năng tiếp cận và chất lượng tương tác

Tính nhất quán cũng bao gồm khả năng sử dụng được với nhiều cách tương tác. Portal cần hỗ trợ bàn phím, focus rõ ràng, nhãn form dễ hiểu, thông báo lỗi gắn với trường và tương phản đủ. CLI cần trợ giúp, ví dụ, output có thể đọc bằng screen reader và không phụ thuộc vào màu để truyền đạt trạng thái. IDE extension cần tránh chiếm quyền điều khiển workspace hoặc tạo thông báo quá mức.

Một số thực hành:

- Dùng cùng thuật ngữ và cách giải thích giữa tài liệu, form, CLI help và lỗi API.
- Phân biệt hành động chính, hành động nguy hiểm và hành động không thể hoàn tác.
- Cho phép xem trước tham số hoặc diff trước khi áp dụng thay đổi có ảnh hưởng lớn.
- Nêu rõ environment và resource scope trước khi chạy lệnh hoặc xác nhận.
- Không chỉ dùng màu xanh/đỏ để thể hiện thành công/thất bại; kèm nhãn và mô tả.
- Hiển thị tiến trình dài hạn và cho phép rời kênh mà job vẫn có thể được tra cứu.
- Cung cấp đường dẫn tới tài liệu, hướng dẫn khắc phục và kênh hỗ trợ phù hợp.

Với thao tác có tác động cao như xóa resource, thay đổi production hoặc cấp quyền, cần xác nhận theo mức rủi ro và policy. Xác nhận không nên là một hộp thoại hình thức; nó cần nêu rõ resource, environment, tác động và khả năng khôi phục.

## Theo dõi trải nghiệm xuyên kênh

Muốn biết trải nghiệm có nhất quán hay không, cần liên kết hành trình giữa các kênh. Dùng `job_id`, `resource_id`, `principal_id` ở dạng phù hợp, `channel`, `operation` và `correlation_id` để nối event, log và trace. Không dùng email hoặc thông tin cá nhân trực tiếp làm khóa analytics nếu một định danh giả danh có thể đáp ứng nhu cầu.

Các chỉ số có thể theo dõi:

| Nhóm | Chỉ số | Câu hỏi |
| --- | --- | --- |
| Khả năng tiếp cận | Tỷ lệ operation có thể thực hiện ở các kênh được hỗ trợ | Developer có thể dùng kênh phù hợp với công việc không? |
| Tính nhất quán | Chênh lệch success rate và error rate theo channel cho cùng operation | Cùng yêu cầu có cho kết quả tương đương không? |
| Chuyển kênh | Tỷ lệ job được bắt đầu ở một kênh và tra cứu ở kênh khác | Người dùng có giữ được ngữ cảnh khi đổi kênh không? |
| Hoàn thành | Tỷ lệ workflow hoàn tất, tỷ lệ abandon và retry | Người dùng có đạt kết quả không? |
| Thời gian | p50/p95 từ submit tới hoàn tất theo operation và channel | Kênh hoặc bước nào tạo thêm độ trễ? |
| Hỗ trợ | Ticket và manual intervention theo channel | Kênh nào khiến người dùng cần trợ giúp nhiều hơn? |
| Chất lượng API | Tỷ lệ lỗi contract, client version và deprecation usage | Các client có tương thích với nền tảng không? |

Không nên kỳ vọng success rate giữa các kênh luôn bằng nhau nếu ngữ cảnh khác nhau. Một portal form có thể chặn lỗi đầu vào sớm; CLI automation có thể gửi nhiều request hơn và gặp nhiều lỗi quota. Cần so sánh cùng operation, cùng điều kiện và cùng loại người dùng, sau đó điều tra nguyên nhân chênh lệch.

### Phân tích hành trình chuyển kênh

Ví dụ, developer tìm template trên portal, tạo service bằng CLI và theo dõi job trong IDE. Nếu event có cùng job ID, nhóm platform có thể tái dựng hành trình:

```mermaid
sequenceDiagram
    actor Dev as Developer
    participant Portal
    participant CLI
    participant API as Platform API
    participant Job as Job Service
    participant IDE

    Dev->>Portal: Tìm template và xem điều kiện
    Portal-->>Dev: Template ID và version
    Dev->>CLI: platform service create
    CLI->>API: POST /services
    API->>Job: Tạo job
    Job-->>API: job_id, QUEUED
    API-->>CLI: 202 Accepted
    Dev->>IDE: Mở trạng thái job
    IDE->>API: GET /jobs/{job_id}
    API-->>IDE: RUNNING / SUCCEEDED
    IDE-->>Dev: Trạng thái và resource link
```

Phân tích này giúp phát hiện trường hợp portal cung cấp template version cũ, CLI không chuyển đủ tham số hoặc IDE hiển thị trạng thái chậm hơn job service. Nó cũng cho biết nơi developer thường chuyển kênh để nhóm thiết kế luồng liền mạch hơn.

## Ví dụ triển khai theo từng giai đoạn

Một nhóm platform có thể bắt đầu với năng lực tạo service và mở rộng dần:

| Giai đoạn | Phạm vi | Kết quả cần xác nhận |
| --- | --- | --- |
| 1. Chuẩn hóa nghiệp vụ | Định nghĩa service, template, create operation, job state và error model | Có hợp đồng được review và ví dụ request/response |
| 2. Platform API | Xây API, auth, policy, job tracking, audit và idempotency | Một operation hoạt động qua API với trạng thái đáng tin cậy |
| 3. Portal | Tạo form, catalog discovery, trang job và resource detail | Developer hoàn thành workflow từ đầu tới cuối qua portal |
| 4. CLI | Bao operation chuẩn vào lệnh, help, JSON output và exit code | Cùng request tạo cùng loại job và kết quả như portal |
| 5. IDE và CI/CD | Tích hợp context repository, pipeline và status link | Người dùng có thể bắt đầu hoặc theo dõi trong ngữ cảnh làm việc |
| 6. GitOps và mở rộng | Hỗ trợ khai báo desired state, reconciliation và nhiều loại resource | Các kênh dùng chung identity, policy, trạng thái và audit |

Không cần chờ mọi kênh hoàn thiện mới đưa một năng lực vào sử dụng. Tuy nhiên, ngay từ đầu nên xác định hợp đồng và mô hình trạng thái đủ ổn định để kênh tiếp theo có thể tái sử dụng.

## Kiểm thử tính nhất quán

Kiểm thử đa kênh cần xác minh cả hợp đồng lẫn trải nghiệm. Một bộ kiểm tra hữu ích có thể gồm:

- **Contract tests:** portal, CLI và automation gửi request hợp lệ theo cùng schema; server trả cùng error code và resource/job model.
- **Policy tests:** cùng principal, action và resource phải nhận cùng quyết định policy dù request đến từ kênh khác nhau.
- **Lifecycle tests:** trạng thái job và resource được phản ánh nhất quán qua API, portal, CLI và IDE.
- **Idempotency tests:** gửi lại request sau timeout không tạo resource hoặc job trùng ngoài dự kiến.
- **Compatibility tests:** client cũ hoạt động trong thời gian hỗ trợ và nhận cảnh báo deprecation phù hợp.
- **Accessibility tests:** thao tác chính có thể thực hiện bằng bàn phím và output có thể đọc, hiểu mà không phụ thuộc màu sắc.
- **Journey tests:** developer có thể bắt đầu ở kênh này và tiếp tục ở kênh khác bằng cùng định danh.

Ví dụ, một scenario end-to-end có thể kiểm tra: tạo service từ portal, lấy job ID, truy vấn cùng job bằng CLI, xem resource link trong IDE và xác nhận audit event ghi nhận đúng principal cùng channel khởi tạo. Scenario cần chạy trên môi trường thử nghiệm với dữ liệu giả, không dùng credential production trong test.

## Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Mỗi kênh tự viết business rule | Quyền, validation và kết quả không đồng nhất | Đưa rule vào API/service nghiệp vụ dùng chung |
| Cố làm mọi giao diện giống hệt nhau | Kênh không phù hợp ngữ cảnh, thao tác trở nên cồng kềnh | Giữ semantics chung, tối ưu presentation theo kênh |
| API chỉ phục vụ portal | CLI, IDE và automation phải reverse-engineer hành vi | Thiết kế API như hợp đồng sản phẩm độc lập |
| CLI chỉ có output dạng văn bản | Script dễ vỡ khi output thay đổi | Hỗ trợ JSON, exit code và schema ổn định |
| Mỗi kênh tự quản lý trạng thái job | Người dùng thấy các trạng thái mâu thuẫn | Dùng job service làm nguồn dữ liệu chuẩn |
| Quyền khác nhau theo kênh mà không có lý do | Tạo đường vòng hoặc đặc quyền ngoài ý muốn | Quyết định theo principal, action, resource và policy |
| Không có idempotency | Retry từ client tạo resource trùng | Dùng idempotency key và operation an toàn khi chạy lại |
| Tài liệu bị sao chép ở nhiều nơi | Nội dung nhanh lỗi thời và mâu thuẫn | Duy trì nguồn tài liệu chuẩn và liên kết từ từng kênh |
| Không có correlation ID xuyên kênh | Khó điều tra job và hỗ trợ người dùng | Dùng job/resource ID và trace context chung |
| Đo lượt dùng thay cho hoàn thành | Đánh giá sai chất lượng trải nghiệm | Đo completion, error, time, abandon và support |

## Checklist trước khi mở rộng một năng lực sang kênh mới

Trước khi công bố operation qua portal, CLI, IDE hoặc automation, nhóm nền tảng nên xác nhận:

- operation, resource, schema, default và error code đã được định nghĩa;
- API/service nghiệp vụ là nơi thực thi validation, policy và authorization;
- mỗi kênh dùng đúng hợp đồng chung và không tự tạo business rule riêng;
- trạng thái job/resource và kết quả được truy vấn từ nguồn dữ liệu chuẩn;
- request có idempotency phù hợp và job có thể theo dõi sau khi client ngắt kết nối;
- identity người dùng và workload được phân biệt, audit có principal và channel;
- output có cấu trúc cho automation và thông báo dễ hiểu cho người dùng;
- versioning, deprecation và migration được tài liệu hóa;
- tài liệu, ví dụ và hướng dẫn khắc phục thống nhất;
- hành trình chuyển kênh, khả năng tiếp cận và các chỉ số trải nghiệm đã được kiểm tra.

Trải nghiệm đa kênh tốt giúp developer chọn cách tương tác phù hợp mà vẫn nhận được cùng một năng lực nền tảng. Khi portal, CLI, IDE, API và automation chia sẻ hợp đồng, policy, trạng thái và định danh, IDP trở nên dễ học, dễ tích hợp và dễ vận hành hơn. Nhóm nền tảng cũng có thể phát triển từng kênh theo nhu cầu mà không nhân bản logic nghiệp vụ hoặc làm phân mảnh trải nghiệm self-service.
