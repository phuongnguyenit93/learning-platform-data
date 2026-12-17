# Bàn giao mã, artifact, hợp đồng, cấu hình, pipeline và runbook cho người tiếp nhận

> **Trọng tâm bài học:** nối mã nguồn, artifact, hợp đồng, cấu hình và bằng chứng pipeline thành một hồ sơ mà người nhận có thể tự đọc và ra quyết định trên giấy. **Nguyên tắc cốt lõi:** mọi kết luận tiếp nhận phải nêu đúng đối tượng, phạm vi bằng chứng và vai trò chịu trách nhiệm; việc nhận hồ sơ không xác nhận quyền hoặc khả năng vận hành thực tế.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Lập một chỉ mục bàn giao có thể truy vết từ yêu cầu đến bằng chứng.
- Phân biệt bản mã nguồn, bản phân phối, ảnh môi trường và báo cáo pipeline.
- Mô tả hợp đồng HTTP, CLI, dữ liệu và tác vụ nền đủ để người tiếp nhận hiểu giới hạn tương thích.
- Bàn giao lược đồ cấu hình và trách nhiệm đối với bí mật mà không đưa giá trị bí mật vào hồ sơ.
- Viết runbook theo quyết định, biết điểm dừng và điều kiện cần bổ sung bằng chứng.
- Tổ chức diễn tập trên giấy và ghi nhận chấp nhận hoặc từ chối theo vai trò.

## Mục đích của một cuộc bàn giao

Trong đồ án ứng dụng Python, gửi một kho mã và nói “mọi thứ ở trong đó” chưa phải là bàn giao. Người tiếp nhận cần biết **đang nhận phiên bản nào, bằng chứng nào thuộc phiên bản đó, giới hạn sử dụng là gì và ai có quyền quyết định khi có bất thường**. Mục tiêu là giảm những giả định chỉ tồn tại trong đầu tác giả.

Một bộ hồ sơ tốt nối được chuỗi sau:

> Yêu cầu đã chốt → mã nguồn có định danh → artifact có định danh → hợp đồng và cấu hình tương ứng → bằng chứng pipeline → quyết định tiếp nhận và giới hạn trách nhiệm.

Bài học thuộc phạm vi xây dựng và phát hành ứng dụng Python: công cụ dòng lệnh, dịch vụ web, môi trường và phụ thuộc, cơ sở dữ liệu, API, tác vụ nền, giao diện WSGI hoặc ASGI, kiểm thử và đóng gói. Trọng tâm ở đây là **bàn giao thông tin về những thành phần đó**, không phải thực hiện lại các công việc kỹ thuật ấy.

**Giới hạn bài học:** toàn bộ tên ứng dụng, kho, bản phát hành, mã bằng chứng và trạng thái bên dưới đều là dữ liệu giả định cho một ứng dụng do nhóm hư cấu sở hữu. Các đường dẫn chỉ là tham chiếu trong hồ sơ mẫu, không phải tệp được cung cấp kèm bài. Không có địa chỉ dịch vụ, tài khoản hay người liên hệ thật. Bài không yêu cầu truy cập kho, gọi API, chạy mã, kiểm thử, cài đặt, dựng gói, phát hành, triển khai hay khôi phục dữ liệu. Hoạt động thực hành chỉ là đọc các bảng dữ kiện, lập hồ sơ và ra quyết định trên giấy.

## Sản phẩm mẫu: hồ sơ bàn giao Sổ Việc 1.4.0

Nhóm A xây dựng **Sổ Việc**, ứng dụng Python nội bộ giả định để quản lý phiếu công việc và tạo báo cáo tổng hợp. Nhóm B sẽ nhận trách nhiệm bảo trì tài liệu và đánh giá khả năng tiếp quản kỹ thuật. Các vai trò trong bài không tương ứng với người thật.

| Dữ kiện chốt cho bài tập | Giá trị giả định |
|---|---|
| Mã hồ sơ bàn giao | `HO-SV-140-R1` |
| Mốc bàn giao | `T0`, mốc quy ước của bài tập, không phải lịch hẹn |
| Tên distribution / import package | `soviec` / `soviec` |
| Phiên bản ứng dụng | `1.4.0` |
| Kho nguồn | `REPO-SV`, định danh nội bộ hư cấu, không có URL |
| Ref phát hành dễ đọc | `v1.4.0` |
| Ref nguồn cố định | `<COMMIT_SV_140>`, chỗ trống đại diện định danh đầy đủ |
| Hồ sơ runtime được công bố | CPython `3.12.8`, Linux x86-64 |
| Giới hạn Python trong metadata mẫu | `>=3.12,<3.13` |
| Bề mặt sử dụng | HTTP API đọc phiếu, yêu cầu báo cáo; CLI đọc báo cáo đã tạo |
| Thành phần xử lý | API theo ASGI; worker báo cáo là tiến trình riêng |
| Dữ liệu và hàng đợi | CSDL quan hệ và hàng đợi, chỉ dùng mã vai trò, không có kết nối thật |
| Revision dữ liệu / thông điệp | `SVDB-18` / `report.requested.v1` |
| Run pipeline được tham chiếu | `RUN-SV-140-A`, lần thử `1` |
| Mục tiêu giữ bộ hồ sơ phát hành | Ít nhất đến `T0 + 180 ngày`, quy ước riêng của tình huống |
| Ngoài phạm vi | Lập lịch báo cáo định kỳ, API ghi phiếu, chuyển giao dữ liệu người dùng thật |

Các giá trị trong dấu `<...>` là **placeholder**, không phải hash, token hoặc kết quả đã xác minh. Trong sản phẩm thực, trường định danh nguồn và digest phải được thay bằng giá trị đầy đủ từ quy trình được phép. Trong bài này giữ nguyên placeholder; không tự tạo một chuỗi trông giống bằng chứng thật.

Hai mức tiếp nhận phải được phân biệt ngay từ đầu:

1. **Tiếp nhận hồ sơ:** người nhận hiểu được bộ tài liệu, tìm được các quan hệ giữa chúng và biết những điểm còn thiếu.
2. **Tiếp quản vận hành:** một quyết định khác, đòi hỏi ủy quyền, quyền truy cập thích hợp và bằng chứng thực tế còn hiệu lực. Diễn tập trên giấy không đáp ứng mức này.

Một chữ ký “đã nhận tài liệu” không đồng nghĩa với “được phép thay đổi hệ thống”.

## Thiết kế chỉ mục: một điểm vào, nhiều nguồn sự thật rõ ràng

### Đừng biến biên bản thành bản sao của toàn bộ kho

Chỉ mục bàn giao nên ngắn, nhưng mỗi mục phải trả lời bốn câu hỏi: **cái gì, thuộc phiên bản nào, đối chiếu ở đâu, ai chịu trách nhiệm**. Mô tả lặp lại dễ lỗi thời; chỉ dẫn tới đúng bản có định danh hữu ích hơn.

Bản đồ kho dưới đây là bản mô tả tĩnh. Không có yêu cầu tạo hoặc mở các tệp này:

| Tham chiếu trong `REPO-SV` tại `<COMMIT_SV_140>` | Vai trò trong hồ sơ | Điều người tiếp nhận cần đọc được |
|---|---|---|
| `pyproject.toml` | Metadata đóng gói | Tên, version, Python, phụ thuộc, build backend, entry point CLI |
| `src/soviec/` | Phạm vi mã ứng dụng | Ranh giới API, nghiệp vụ, truy cập dữ liệu và worker |
| `dependency-snapshots/` | Snapshot phụ thuộc theo hồ sơ môi trường | Runtime nào, nhóm phụ thuộc nào, công cụ/phiên bản đã tạo snapshot |
| `contracts/openapi.yaml` | Hợp đồng HTTP `HTTP-SV-1.4` | Dữ liệu vào/ra, lỗi, quyền, phiên bản đặc tả |
| `contracts/cli.md` | Hợp đồng CLI `CLI-SV-1` | Hành vi, định dạng đầu ra, quy ước mã kết thúc |
| `contracts/report-request.schema.json` | Hợp đồng thông điệp `MSG-SV-1` | Trường bắt buộc, phiên bản, nhận diện trùng |
| `data/revision-index.md` | Chỉ mục revision dữ liệu | Revision yêu cầu, tương thích đã biết, điều chưa có bằng chứng |
| `config/config-catalog.md` | Danh mục cấu hình `CFG-SV-3` | Kiểu, bắt buộc, nguồn cung cấp, chủ sở hữu |
| `pipeline/release-definition.yml` | Định nghĩa pipeline | Ref định nghĩa, các cổng kiểm soát và quan hệ đầu vào/đầu ra |
| `handover/runbook.md` | Runbook quyết định `RB-SV-2` | Dấu hiệu, bằng chứng cần đọc, vai trò quyết định, điểm dừng |
| `handover/known-issues.md` | Giới hạn đã biết | Tác động, chủ sở hữu, điều kiện đóng |
| `LICENSE` và `NOTICE` | Quyền sử dụng và ghi nhận | Phạm vi được phép chuyển giao, nghĩa vụ kèm gói |

`pyproject.toml` phân biệt phụ thuộc của hệ thống dựng gói trong `[build-system]` với khóa `dependencies` thuộc bảng `[project]`; `requires-python` mô tả yêu cầu phiên bản Python, còn `[project.scripts]` khai báo entry point dòng lệnh. Vì vậy, chỉ ghi “có pyproject” không đủ để biết môi trường hay giao diện CLI. [Đặc tả pyproject.toml của PyPA](https://packaging.python.org/en/latest/specifications/pyproject-toml/).

### Thứ tự ưu tiên khi các tài liệu không khớp

Hồ sơ mẫu dùng quy tắc quản trị sau, không phải một quy tắc tự động của Git hay Python:

- Manifest bản phát hành xác định **bộ phiên bản được đề nghị bàn giao**.
- Ref mã nguồn cố định xác định nội dung nguồn tương ứng; tên branch không thay thế ref này.
- Hợp đồng có revision xác định giao diện đã cam kết, không phải nội dung trình diễn tùy thời điểm.
- Danh mục cấu hình xác định yêu cầu cấu hình; tệp ví dụ không tự tạo giá trị mặc định.
- Biên bản chấp nhận xác định phạm vi mà người nhận thực sự đồng ý.

Khi chúng mâu thuẫn, không “chọn tài liệu mới nhất” một cách tùy tiện. Ghi một điểm không phù hợp và yêu cầu vai trò sở hữu giải quyết trong hồ sơ. Ví dụ: manifest ghi `1.4.0` nhưng báo cáo kiểm thử ghi `1.3.2` là khoảng trống truy vết, không phải một lỗi trình bày nhỏ.

### Sơ đồ đọc và xét hồ sơ

```mermaid
flowchart TD
    M["Manifest HO-SV-140-R1"] --> S["Ref nguồn cố định"]
    S --> A["Artifact ID và digest riêng"]
    M --> C["Hợp đồng và CFG-SV-3"]
    A --> E["Bằng chứng đúng run và đối tượng"]
    C --> E
    E --> R["Thẻ quyết định RB-SV-2"]
    R --> G{"Đủ tiêu chí A1-A7 trên giấy?"}
    G -->|Chưa| H["Ghi bản nháp và khoảng trống"]
    H --> N["Bổ sung chứng từ đúng khoảng trống"]
    N --> G
    G -->|Có| P["Chấp nhận hồ sơ trong phạm vi mô phỏng"]
```

Các mũi tên biểu thị quan hệ đọc và căn cứ quyết định, không phải pipeline thực thi. Với khoảng trống lưu giữ, chứng từ bổ sung tạo revision hồ sơ `R2`; với khoảng trống khác, không tự coi `R2` là đã giải quyết.

## Manifest bàn giao và định danh artifact

### Manifest là bảng nối, không phải chứng nhận chất lượng

Manifest cần nối được nguồn, sản phẩm và bằng chứng. Sau đây là **biểu diễn dữ liệu tĩnh**, không phải cấu hình triển khai, workflow hoặc đầu vào cho công cụ:

```yaml
handover_id: HO-SV-140-R1
application: soviec
release_version: "1.4.0"
source:
  repository_id: REPO-SV
  readable_ref: v1.4.0
  immutable_ref: "<COMMIT_SV_140>"
runtime_profile:
  id: CPY312-LINUX-X64
  interpreter_snapshot: CPython-3.12.8
  dependency_snapshot_id: DEP-SV-140-LX64
contracts:
  http: HTTP-SV-1.4
  cli: CLI-SV-1
  message: MSG-SV-1
  database_revision: SVDB-18
configuration_catalog: CFG-SV-3
pipeline:
  definition_ref: "<COMMIT_PIPELINE_140>"
  run_id: RUN-SV-140-A
  attempt: 1
artifacts:
  wheel:
    id: ART-SV-140-W
    filename: soviec-1.4.0-py3-none-any.whl
    content_digest: "<SHA256_WHEEL_140>"
  source_distribution:
    id: ART-SV-140-S
    filename: soviec-1.4.0.tar.gz
    content_digest: "<SHA256_SDIST_140>"
  runtime_image:
    id: ART-SV-140-I
    content_digest: "<SHA256_IMAGE_140>"
  evidence_bundle:
    id: EVID-SV-140
    content_digest: "<SHA256_EVIDENCE_140>"
retention:
  required_until: T0-plus-180-days
  archive_receipt: PENDING
runbook: RB-SV-2
acceptance_record: ACCEPT-SV-140-DRAFT
```

Manifest trên không chứa địa chỉ lưu trữ, thông tin đăng nhập hoặc chữ ký thật. Bản tiếp nhận thực phải có bằng chứng về tính toàn vẹn và nguồn gốc theo chính sách của tổ chức; việc các chuỗi placeholder giống nhau trong bài chỉ cho thấy **sự nhất quán của hồ sơ mẫu**.

### Bốn thứ không được đánh đồng

| Thành phần | Chứng minh hoặc hỗ trợ điều gì? | Không tự chứng minh điều gì? |
|---|---|---|
| Kho nguồn tại ref cố định | Nội dung nguồn mà nhóm định bàn giao | Artifact nhận được đã xuất phát từ nguồn đó |
| Wheel và sdist | Hai dạng bản phân phối gắn với version | Toàn bộ môi trường chạy, cấu hình, dữ liệu hoặc tính đúng nghiệp vụ |
| Ảnh runtime | Một thành phần môi trường được định danh riêng | Cấu hình ngoài ảnh, trạng thái dữ liệu, quyền người dùng |
| Gói bằng chứng | Nguồn ghi nhận kiểm tra và quyết định | Kết luận có còn đúng cho một artifact hoặc môi trường khác hay không |

Tên wheel có các phần distribution, version, Python tag, ABI tag và platform tag. `py3-none-any` trong tên mẫu nói về tag của **wheel này**, không đảm bảo rằng mọi phụ thuộc hoặc mọi cách sử dụng của ứng dụng chạy trên mọi nền tảng. [Đặc tả wheel của PyPA](https://packaging.python.org/en/latest/specifications/binary-distribution-format/).

Các điểm cần làm rõ trong hồ sơ Python:

- Khoảng phiên bản phụ thuộc trong metadata không phải snapshot đầy đủ của một lần giải phụ thuộc cụ thể.
- Snapshot phải nêu định dạng, công cụ tạo, phiên bản công cụ, nhóm phụ thuộc và môi trường mục tiêu. Không coi mọi tệp có chữ “lock” là tương đương.
- Tách snapshot runtime với snapshot phục vụ phát triển hoặc tạo báo cáo. Tệp chứa công cụ kiểm tra không mặc nhiên là danh sách runtime.
- Không dùng một thư mục môi trường ảo trên máy tác giả thay cho hồ sơ môi trường. Đường dẫn cục bộ và trạng thái ngoài kho có thể không được ghi lại.
- Nếu có thành phần native hoặc tệp dữ liệu đi kèm gói, ghi rõ chúng trong danh mục. Tag wheel thuần Python của gói chính không xóa ràng buộc của các thành phần phụ thuộc.
- Wheel, sdist và ảnh runtime cần digest riêng. Cùng version không có nghĩa là cùng byte.

Digest giúp nhận diện nội dung theo giá trị kỳ vọng; **digest đứng một mình không xác nhận ai tạo artifact**. Nguồn của giá trị kỳ vọng và hồ sơ provenance cũng cần đáng tin cậy. Attestation có thể bổ sung lời xác nhận có chữ ký về nguồn và quá trình tạo artifact; đó là phần khác với một nhãn “CI xanh”. GitHub mô tả attestation gắn với workflow, kho, commit và sự kiện kích hoạt. [Khái niệm workflow artifacts và attestation](https://docs.github.com/en/actions/concepts/workflows-and-actions/workflow-artifacts).

### Chứng từ nguồn gốc và chứng từ chất lượng là hai lớp

Trong hồ sơ mẫu, `PROV-SV-140` là mã bản ghi nguồn gốc, còn `E-103` là mã báo cáo kiểm thử. Người tiếp nhận phải đọc được:

- Đối tượng của bản ghi là wheel, ảnh runtime hay gói báo cáo nào, với digest nào.
- Nguồn, định nghĩa pipeline và lần chạy nào tạo ra đối tượng đó.
- Vai trò nào đã đánh giá bản ghi; kết quả và giới hạn của đánh giá là gì.
- Bản ghi có bao trùm đúng artifact đang bàn giao hay chỉ một sản phẩm trung gian.

Có attestation không đồng nghĩa không còn lỗi nghiệp vụ; có báo cáo kiểm thử tốt không đồng nghĩa biết nguồn gốc artifact. Khả năng sử dụng tính năng attestation phụ thuộc nền tảng và điều kiện dịch vụ, nên hồ sơ không mặc định một tính năng cụ thể luôn sẵn có. [Hướng dẫn chính thức về artifact attestations của GitHub](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations).

## Hợp đồng: bàn giao điều bên nhận được quyền trông đợi

Một giao diện có tài liệu cú pháp nhưng không có ý nghĩa nghiệp vụ vẫn để lại quá nhiều phỏng đoán. Hồ sơ Sổ Việc chia hợp đồng thành bốn nhóm và gắn revision cho từng nhóm.

### Hợp đồng HTTP `HTTP-SV-1.4`

Bản mô tả dùng OpenAPI `3.1.1` làm phiên bản đã chốt của tình huống, không tuyên bố đây là phiên bản mới nhất. OpenAPI mô tả giao diện HTTP, trong đó có operation, tham số, request, response và cơ chế bảo mật; bản mô tả không thay cho cơ chế thực thi quyền trong ứng dụng. [Đặc tả OpenAPI 3.1.1](https://spec.openapis.org/oas/v3.1.1.html).

Bảng sau là trích yếu hợp đồng, không phải yêu cầu gọi đến một dịch vụ:

| Operation giả định | Dữ liệu và kết quả cam kết | Lỗi và giới hạn cần công bố |
|---|---|---|
| `listTickets`, `GET /v1/tickets` | Danh sách phiếu trong phạm vi vai trò đọc; phân trang bằng con trỏ, tối đa 100 mục/trang | `400` khi tham số sai; không coi thứ tự trang là snapshot cố định nếu dữ liệu thay đổi |
| `createReportJob`, `POST /v1/report-jobs` | Nhận khoảng ngày UTC và khóa chống lặp; `202` kèm `job_id` nghĩa là đã tiếp nhận yêu cầu | Không có nghĩa là báo cáo hoàn tất; `409` nếu cùng khóa nhưng nội dung yêu cầu khác |
| `getReportJob`, `GET /v1/report-jobs/{job_id}` | `200` với trạng thái `queued`, `running`, `succeeded` hoặc `failed`; chỉ `succeeded` có `result_id` | `404` cho đối tượng không hiện hữu hoặc ngoài phạm vi được thấy, theo quyết định của hợp đồng mẫu |
| Quy tắc chung | Tham chiếu quyền `tickets:read` và `reports:create` được mô tả trong hồ sơ quyền hư cấu | `401` khi thông tin xác thực thiếu/không hợp lệ; `403` khi đã xác thực nhưng không có quyền operation |

Những câu hỏi bàn giao không thể bỏ qua:

- Khoảng ngày tính theo UTC hay múi giờ địa phương? Trong tình huống này, đầu khoảng được tính, cuối khoảng không được tính.
- Phân biệt trường không xuất hiện, chuỗi rỗng và `null` ra sao? Trường `result_id` chỉ xuất hiện khi thành công; không dùng chuỗi rỗng để biểu diễn chưa có kết quả.
- Khóa chống lặp có phạm vi và thời hạn nào? Hồ sơ mẫu quy định theo chủ thể yêu cầu và operation, giữ 24 giờ; ngoài thời hạn đó không hứa chống lặp.
- Khi lỗi, mã lỗi nghiệp vụ có ổn định không? `error_code` và `request_id` là phần ổn định; `message` chỉ phục vụ diễn giải, không phải dữ liệu để client phân nhánh.
- Ai chịu trách nhiệm thông báo thay đổi phá vỡ tương thích? Trong tình huống này là vai trò sở hữu hợp đồng, với quyết định được ghi thành revision mới.

Không đặt ví dụ token thật trong OpenAPI hoặc hồ sơ lỗi. Các ví dụ dữ liệu chỉ được dùng mã giả định như `JOB-DEMO-01`, không trích xuất bản ghi người dùng.

### Hợp đồng CLI `CLI-SV-1`

Không cần chạy CLI để đánh giá hồ sơ có rõ hay không. Người nhận phải đọc được những cam kết sau:

| Thuộc tính | Cam kết của bản mẫu |
|---|---|
| Entry point trong metadata | Tên `soviec`; tham chiếu callable `soviec.cli:main`, chỉ là định danh |
| Tác dụng | Đọc báo cáo đã tạo; không tạo hay sửa phiếu |
| Định dạng | Dữ liệu máy đọc ở stdout theo schema `report-summary.v1`; thông báo diễn giải ở stderr |
| Mã kết thúc | `0`: hoàn thành; `2`: đầu vào không hợp lệ; `3`: báo cáo không có sẵn; `4`: thiếu quyền; `5`: lỗi phụ thuộc |
| Quy tắc tương thích | Không đổi nghĩa mã kết thúc hoặc tên trường ổn định mà không đổi revision hợp đồng |
| Dữ liệu nhạy cảm | Không ghi thông tin xác thực hoặc toàn bộ nội dung phiếu vào thông báo lỗi |

Các mã kết thúc trên là **quy ước của Sổ Việc**, không phải chuẩn chung bắt buộc cho ứng dụng Python. Việc bàn giao phải giữ được phân biệt này.

### Hợp đồng dữ liệu và tác vụ nền

`SVDB-18` là revision dữ liệu mà ứng dụng `1.4.0` yêu cầu trong tình huống. Bản chỉ mục revision phải chỉ rõ bảng khái niệm, chủ sở hữu và giới hạn dữ liệu; không chứa bản sao dữ liệu thật. Ví dụ: phiếu có `ticket_id`, báo cáo có `job_id`, còn liên kết từ job đến kết quả chỉ hợp lệ sau trạng thái thành công.

Thông điệp `report.requested.v1` có các trường bắt buộc `event_id`, `schema_version`, `job_id`, `requested_at` và `range_utc`. Hồ sơ mẫu ghi nhận các quyết định:

- Hàng đợi có thể giao lại thông điệp; không cam kết “đúng một lần”.
- Worker phải có hành vi chống xử lý trùng theo hợp đồng nghiệp vụ; báo cáo bằng chứng cần chỉ rõ phạm vi đã đánh giá, không chỉ ghi “có retry”.
- Không cam kết thứ tự giữa hai job độc lập. Thứ tự hiển thị trong một báo cáo là quy tắc riêng.
- Lỗi tạm thời và lỗi dữ liệu không hợp lệ là hai loại khác nhau. Runbook không cho phép một quyết định “thử lại tất cả” chỉ vì có hàng đợi tồn đọng.
- Khi đổi schema thông điệp, cần ghi ma trận producer/consumer tương thích và khoảng chuyển tiếp. Chỉ tăng version ứng dụng không giải thích được tương thích thông điệp.

Bảng tương thích dữ liệu của tình huống:

| Cặp thành phần | Kết luận trong hồ sơ mẫu | Ý nghĩa với người nhận |
|---|---|---|
| Ứng dụng `1.4.0` và `SVDB-18` | Có báo cáo giả định `DATA-SV-140-18` | Có đầu mối xem xét bằng chứng cho đúng cặp này, chưa phải xác nhận độc lập |
| Worker `1.4.0` và `MSG-SV-1` | Có báo cáo giả định `MSG-SV-140-1` | Phạm vi của báo cáo không bao trùm schema thông điệp khác |
| Ứng dụng `1.3.2` và `SVDB-18` | Chưa có bằng chứng | Không có cơ sở chấp thuận phương án quay về bản cũ |
| Worker cũ và schema thông điệp tương lai | Ngoài phạm vi | Không được suy rộng khả năng tương thích |

**Phiên bản mã cũ còn được giữ không có nghĩa là phương án quay lui đã sẵn sàng.** Trạng thái dữ liệu, thông điệp đang chờ và cấu hình có thể không tương thích với phiên bản ấy. Bài học chỉ yêu cầu ghi quyết định và khoảng trống bằng chứng, không cung cấp quy trình thay đổi hay khôi phục hệ thống.

### Giao diện tiến trình và ranh giới ASGI

Sổ Việc công bố API theo ASGI và worker riêng. Hồ sơ cần ghi rõ vai trò API, worker, bộ lập lịch nếu có, cùng thành phần sở hữu các tác vụ nền. Trong tình huống này không có bộ lập lịch.

ASGI là giao diện giữa protocol server và ứng dụng Python; ứng dụng giao tiếp qua scope và các hàm nhận/gửi sự kiện bất đồng bộ. Đây không phải tên một máy chủ cụ thể. Không thể đổi nhãn WSGI thành ASGI rồi mặc định mọi đặc tính của tiến trình được giữ nguyên. [Đặc tả ASGI](https://asgi.readthedocs.io/en/stable/specs/main.html).

Với một ứng dụng dùng WSGI, hồ sơ tương đương phải ghi rõ WSGI và ranh giới tác vụ riêng của nó. Không cần thêm một biến thể WSGI giả tạo vào hồ sơ Sổ Việc chỉ để đủ danh mục.

## Cấu hình: bàn giao lược đồ và trách nhiệm, không bàn giao bí mật

### Danh mục `CFG-SV-3`

Một tệp cấu hình mẫu đầy placeholder không đủ nếu không biết trường nào bắt buộc, trường nào được phép thiếu và ai cung cấp giá trị. Danh mục mẫu dưới đây không phải tệp môi trường có thể sử dụng:

| Khóa khái niệm | Kiểu, giới hạn của tình huống | Bắt buộc / mặc định | Nguồn được mô tả, không phải giá trị | Chủ sở hữu |
|---|---|---|---|---|
| `SV_ENVIRONMENT` | Enum theo danh mục môi trường được duyệt | Bắt buộc, không mặc định | `<ENVIRONMENT_ID>` | Vai trò nền tảng |
| `SV_DATABASE_REF` | Tham chiếu cấu hình kết nối CSDL | Bắt buộc, không mặc định | `<DATABASE_CONFIG_REF>` | Vai trò dữ liệu |
| `SV_QUEUE_REF` | Tham chiếu cấu hình hàng đợi | Bắt buộc cho API và worker | `<QUEUE_CONFIG_REF>` | Vai trò nền tảng |
| `SV_IDENTITY_REF` | Tham chiếu cơ chế xác thực đã duyệt | Bắt buộc cho API và CLI | `<IDENTITY_CONFIG_REF>` | Vai trò danh tính |
| `SV_LOG_LEVEL` | Một trong `INFO`, `WARNING`, `ERROR` | Mặc định `INFO` | Danh mục cấu hình không nhạy cảm | Vai trò ứng dụng |
| `SV_REPORT_RETENTION_DAYS` | Số nguyên từ 1 đến 30 ngày | Bắt buộc, không mặc định | `<RETENTION_POLICY_VALUE>` | Vai trò dữ liệu |
| `SV_REPORT_LIMIT` | Số nguyên từ 1 đến 100000 phiếu/báo cáo | Mặc định 10000 | Danh mục cấu hình không nhạy cảm | Vai trò ứng dụng |

Các giới hạn số là quyết định mẫu, không phải khuyến nghị mặc định cho mọi hệ thống. `SV_REPORT_RETENTION_DAYS` quy định vòng đời **báo cáo nghiệp vụ**, khác hoàn toàn yêu cầu giữ **hồ sơ phát hành 180 ngày**. Nhầm hai thời hạn này có thể làm xóa mất bằng chứng cần giữ hoặc giữ dữ liệu nghiệp vụ quá lâu.

Hồ sơ cấu hình cần mô tả thêm:

- Thành phần nào đọc từng khóa; khóa chỉ dùng cho worker không nên bị hiểu thành yêu cầu của CLI.
- Thứ tự ưu tiên giữa các nguồn và thời điểm có hiệu lực. Quy ước mẫu: cấu hình đã được duyệt cho môi trường được ưu tiên hơn giá trị mặc định; không nêu một cơ chế nạp cụ thể chưa được chứng minh.
- Khi thiếu hoặc sai khóa bắt buộc, thành phần bị coi là không đủ điều kiện sử dụng; không tự suy ra một giá trị “có vẻ hợp lý”.
- Bằng chứng cấu hình phải liên kết được với revision danh mục, thành phần và môi trường giả định; không chỉ là ảnh chụp một trang thiết lập.
- Nếu có thay đổi bí mật, ghi vai trò chịu trách nhiệm và loại bằng chứng hoàn thành. Không ghi giá trị, lịch sử giá trị hay kênh trao đổi bí mật vào hồ sơ chung.

### Bảng trách nhiệm đối với thông tin nhạy cảm

| Điều có thể ghi trong hồ sơ | Điều không được đưa vào hồ sơ |
|---|---|
| Tên logic của loại bí mật, vai trò sở hữu, phạm vi sử dụng | Mật khẩu, token, khóa riêng, cookie phiên |
| Mã yêu cầu cấp quyền đã được làm sạch dữ liệu | Nội dung tệp môi trường thật hoặc chuỗi kết nối có thông tin đăng nhập |
| Vai trò được đề nghị tiếp nhận quyền và trạng thái đề nghị | Tuyên bố “đã có quyền” khi chưa có biên bản phù hợp |
| Chính sách vòng đời, trách nhiệm khi đổi hoặc thu hồi | Bản chụp cấu hình có giá trị nhạy cảm trong lịch sử hay phần đính kèm |

Trong bài không thực hiện cấp quyền hoặc chia sẻ tệp. Mẫu chỉ ghi “chưa xác nhận quyền thực tế”. Việc một vai trò xuất hiện trong bảng trách nhiệm không tự cấp bất kỳ quyền nào.

## Pipeline: bàn giao bằng chứng của đúng lần chạy

### Không bàn giao một huy hiệu thay cho chuỗi bằng chứng

Người nhận cần tách **định nghĩa pipeline**, **một lần chạy cụ thể**, **kết quả từng cổng** và **artifact đầu ra**. Cùng workflow nhưng ref đầu vào, môi trường hoặc lần thử khác nhau có thể tạo bộ bằng chứng khác nhau.

Tối thiểu mỗi báo cáo cần ghi:

- Mã báo cáo, mã run và lần thử.
- Ref nguồn, ref định nghĩa pipeline, hồ sơ runtime và snapshot phụ thuộc.
- Đối tượng được đánh giá: nguồn, wheel, ảnh runtime hay hợp đồng.
- Kết quả, phần bỏ qua, ngoại lệ, thời điểm và giới hạn áp dụng.
- Artifact đầu ra và nơi tham chiếu trong manifest.
- Vai trò đánh giá, chính sách chấp nhận và thời hạn giữ bằng chứng.

Bảng dữ kiện tĩnh cho `RUN-SV-140-A`, lần thử `1`:

| Mã | Chứng từ giả định trong `EVID-SV-140` | Trạng thái mô phỏng | Liên kết quan trọng |
|---|---|---|---|
| `E-101` | Tóm tắt nguồn và metadata | Đạt trong bộ dữ kiện | `<COMMIT_SV_140>`, version `1.4.0`, hồ sơ CPython đã nêu |
| `E-102` | Danh mục sản phẩm và nguồn gốc | Đạt trong bộ dữ kiện | Wheel `ART-SV-140-W`, sdist `ART-SV-140-S`, ảnh `ART-SV-140-I`, bản ghi `PROV-SV-140` |
| `E-103` | Báo cáo kiểm thử tự động đã có | Đạt trong bộ dữ kiện | 128 ca thành công, 0 thất bại, 2 bỏ qua; cùng ref nguồn |
| `E-104` | Đối chiếu hợp đồng và dữ liệu | Đạt trong phạm vi báo cáo | `HTTP-SV-1.4`, `CLI-SV-1`, `MSG-SV-1`, `SVDB-18` |
| `E-105` | Đối chiếu danh mục cấu hình | Đạt về cấu trúc hồ sơ | `CFG-SV-3`; không có giá trị bí mật, không chứng minh quyền hoặc cấu hình thực tế |
| `E-106` | Tóm tắt thành phần phụ thuộc và giấy phép | Không có mục chặn theo chính sách mẫu | `DEP-SV-140-LX64`; không phải cam kết không có lỗ hổng ở mọi thời điểm |
| `E-107` | Bảng giới hạn và ngoại lệ | Có 2 mục được mô tả | Bộ lập lịch ngoài phạm vi; chưa có bằng chứng bản `1.3.2` tương thích `SVDB-18` |
| `E-108` | Chứng từ lưu giữ artifact và bằng chứng | **Thiếu** | Kho CI mẫu chỉ giữ đến `T0 + 7 ngày`; chưa có biên bản giữ đến `T0 + 180 ngày` |

Hai ca bỏ qua trong `E-103` đều liên quan tính năng lập lịch chưa thuộc `1.4.0`; hồ sơ mẫu ghi chúng trong `E-107`. Nếu không có lời giải thích này, người nhận không được tự kết luận rằng mọi bỏ qua đều vô hại. Các số liệu trên là dữ kiện bài tập, không phải kết quả chạy trong quá trình học.

`E-103` đánh giá nguồn và một phần hành vi theo phạm vi báo cáo, không tự chứng minh artifact nhận được đúng byte. `E-102` giải quyết quan hệ nguồn–sản phẩm. Người nhận phải nối hai lớp này, không đổi tên báo cáo kiểm thử thành chứng nhận artifact.

### Tuổi thọ bằng chứng là một tiêu chí bàn giao

Trong GitHub Actions, artifact là tệp hoặc tập tệp do workflow tạo; artifact và cache phụ thuộc phục vụ mục đích khác nhau. Cache không phải kho lưu trữ bản phát hành có cam kết vòng đời. [Phân biệt artifact và cache trong GitHub Docs](https://docs.github.com/en/actions/concepts/workflows-and-actions/workflow-artifacts).

Nền tảng cũng có chính sách giữ artifact; cấu hình thời hạn còn chịu giới hạn của kho hoặc tổ chức. Vì vậy không suy ra rằng một liên kết CI hôm nay còn mở được trong toàn bộ thời gian bảo trì. Con số 7 và 180 ngày ở bài này là **dữ kiện giả định**, không phải thời hạn mặc định của nhà cung cấp. [Tài liệu lưu trữ workflow artifacts](https://docs.github.com/en/actions/tutorials/store-and-share-data).

Kết luận từ `E-108`: bộ hồ sơ chưa đạt tiêu chí lưu giữ đã chốt. Cần một bản ghi bổ sung nêu rõ đối tượng nào được giữ, digest nào, đến mốc nào, vai trò sở hữu và ai xác nhận. Ghi “sẽ lưu sau” không tương đương chứng từ đã hoàn thành. Bài không yêu cầu tải xuống, sao chép hay chia sẻ bất kỳ artifact thật nào.

## Runbook quyết định cho người tiếp nhận

### Runbook khác một danh sách lệnh

Runbook của bộ hồ sơ này giúp người nhận **phân loại và quyết định**, không thay quyền quyết định của người có trách nhiệm. Mỗi thẻ phải có dấu hiệu, bằng chứng để đọc, điều không được suy luận, vai trò quyết định và điều kiện kết thúc.

Mẫu thẻ tĩnh:

```text
Mã thẻ:
Dấu hiệu được nêu trong hồ sơ hoặc thẻ diễn tập:
Phiên bản và phạm vi ảnh hưởng:
Bằng chứng đã có / bằng chứng còn thiếu:
Kết luận được phép rút ra:
Điểm dừng:
Vai trò có thẩm quyền quyết định:
Điều kiện xem xét lại:
Bản ghi kết quả diễn tập:
```

Runbook không chứa thông tin đăng nhập hoặc một lệnh có thể làm thay đổi dữ liệu. Với tình huống vượt phạm vi, kết quả đúng có thể là “chưa đủ căn cứ, không chấp thuận phương án được đề nghị”.

### Các thẻ quyết định của `RB-SV-2`

| Thẻ và dấu hiệu trên giấy | Bằng chứng cần đối chiếu | Quyết định phù hợp | Điểm dừng và vai trò |
|---|---|---|---|
| `RB-01`: version giống nhau nhưng digest wheel khác manifest | Manifest, danh mục `E-102`, bản ghi nguồn gốc có cùng đối tượng hay không | Ghi không phù hợp về định danh, chưa chấp nhận artifact đó | Không lấy tên tệp làm bằng chứng thay thế; vai trò phát hành phải giải trình |
| `RB-02`: cấu hình mẫu thiếu khóa bắt buộc | `CFG-SV-3`, bản ghi cấu hình theo vai trò, yêu cầu thành phần | Ghi hồ sơ cấu hình chưa đủ; không tự điền giá trị | Không xin hoặc ghi bí mật vào biên bản; vai trò cấu hình chịu trách nhiệm |
| `RB-03`: yêu cầu báo cáo đã nhận nhưng chưa có kết quả | Hợp đồng trạng thái job, báo cáo về worker và giới hạn trong hồ sơ | Phân biệt `202` với hoàn tất; ghi thiếu bằng chứng xử lý nếu có | Không coi gửi lại hàng loạt là biện pháp mặc định; vai trò ứng dụng và hàng đợi đánh giá |
| `RB-04`: đề nghị dùng lại bản `1.3.2` trong khi dữ liệu là `SVDB-18` | Ma trận tương thích, `E-107`, bản ghi quyết định dữ liệu | Không chấp thuận đề nghị khi chưa có bằng chứng cho cặp phiên bản này | Không suy từ “còn artifact cũ” thành “quay lui an toàn”; vai trò dữ liệu và phát hành quyết định |
| `RB-05`: CI đạt nhưng hồ sơ có ca bỏ qua | `E-103`, phạm vi version, giải thích trong `E-107` | Phân loại bỏ qua có nằm trong cam kết bàn giao không | Nếu bỏ qua hành vi bắt buộc, chặn tiếp nhận tương ứng; vai trò chất lượng kết luận |
| `RB-06`: evidence sắp hết thời hạn giữ | `E-108`, yêu cầu giữ 180 ngày, danh mục đối tượng | Chặn kết luận hồ sơ phát hành đầy đủ cho tới khi có chứng từ phù hợp | Không thay bằng cam kết miệng; vai trò lưu giữ và người nhận xác nhận |
| `RB-07`: tài liệu nói ASGI nhưng bảng tiến trình ghi WSGI | Hợp đồng tiến trình, ref nguồn và `E-102` | Ghi mâu thuẫn kiến trúc, yêu cầu xác định lại phạm vi | Không tự đổi cấu hình máy chủ; vai trò kiến trúc sở hữu quyết định |
| `RB-08`: có đề nghị dùng bản sao dữ liệu làm minh chứng | Danh mục dữ liệu được phép trong hồ sơ, yêu cầu tối thiểu của nghiệm thu | Dùng dữ liệu giả định và mã chứng từ; không đưa bản ghi thật vào dossier | Bất kỳ nhu cầu dữ liệu thật nào cần phạm vi và thẩm quyền riêng |

Các thẻ không khẳng định một nguyên nhân kỹ thuật khi bằng chứng chưa đủ. Ví dụ, “job chưa xong” không chứng minh hàng đợi hỏng; nó có thể chỉ là trạng thái hợp lệ hoặc là thiếu thông tin trong hồ sơ.

### Chỉ tiêu quan sát và trách nhiệm đọc hiểu

Người tiếp nhận nên biết ý nghĩa các chỉ tiêu dù bài không truy cập hệ thống giám sát:

| Chỉ tiêu trong báo cáo giả định | Điều nó giúp nhận diện | Điều chưa kết luận được |
|---|---|---|
| Tỷ lệ phản hồi HTTP lỗi theo operation | Bề mặt API nào có tín hiệu bất thường | Nguyên nhân gốc hay lỗi quyền của một chủ thể cụ thể |
| Tuổi job lâu nhất còn chờ | Công việc bị chậm theo thời gian | Worker chết hay nghiệp vụ đang xử lý hợp lệ |
| Số job lỗi dữ liệu và lỗi phụ thuộc | Nhóm lỗi cần vai trò đánh giá khác nhau | Có nên thử lại hay không khi chưa đọc hợp đồng |
| Revision ứng dụng, cấu hình và dữ liệu được báo cáo | Khả năng lệch bộ phiên bản | Bằng chứng về tính đúng của mọi chức năng |

Nếu tài liệu chỉ viết “xem dashboard”, người nhận vẫn phải hỏi dashboard nào, bộ lọc nào, revision nào, ai đọc và điểm nào cần quyết định. Trong dossier mẫu, thay địa chỉ dashboard bằng mã chứng từ quan sát đã làm sạch và vai trò sở hữu; không cung cấp truy cập thật.

## Tiếp nhận theo vai trò và diễn tập trên giấy

### Trách nhiệm không đồng nghĩa quyền truy cập

| Vai trò hư cấu | Trách nhiệm với hồ sơ | Điều không được ký thay |
|---|---|---|
| Bên giao ứng dụng | Nguồn, artifact, phạm vi chức năng, giải thích giới hạn | Quyết định chấp nhận của người nhận |
| Người nhận bảo trì | Đọc được chuỗi truy vết, xác nhận phần tiếp nhận và điểm tồn | Tuyên bố quyền thực tế hoặc sự sẵn sàng vận hành chưa có bằng chứng |
| Vai trò hợp đồng | Ý nghĩa HTTP, CLI, thông điệp và thay đổi tương thích | Kết luận về vòng đời lưu giữ artifact |
| Vai trò dữ liệu | Revision dữ liệu, chính sách báo cáo, giới hạn quay lui | Kết luận về nguồn gốc wheel |
| Vai trò nền tảng/phát hành | Hồ sơ môi trường, pipeline, lưu giữ, định danh sản phẩm | Chấp nhận nghiệp vụ thay người sở hữu sản phẩm |
| Vai trò chất lượng | Phạm vi báo cáo kiểm thử, ngoại lệ và tiêu chí | Tuyên bố ứng dụng không thể có lỗi |

Biên bản tiếp nhận phải giữ tên vai trò, không cần thông tin liên hệ thật trong bài. Những quyền cần có ở một cuộc bàn giao thực chỉ được liệt kê thành yêu cầu; ở đây trạng thái của mọi quyền thực tế là **chưa xác nhận**.

### Tiêu chí chấp nhận bộ hồ sơ mẫu

| Mã tiêu chí | Tiêu chí có thể quan sát bằng đọc tài liệu | Bằng chứng tối thiểu | Kết quả theo dữ kiện ban đầu |
|---|---|---|---|
| `A1` | Xác định được đúng bộ phiên bản | Manifest và `E-101`, `E-102` thống nhất | Đạt trong mô hình giấy |
| `A2` | Hiểu được giao diện và giới hạn tương thích | Bốn nhóm hợp đồng, ma trận dữ liệu/thông điệp | Đạt trong mô hình giấy, không suy rộng sang bản cũ |
| `A3` | Hiểu cấu hình bắt buộc và chủ sở hữu | `CFG-SV-3`, không lộ giá trị nhạy cảm | Đạt về mô tả, chưa xác nhận cấu hình thực tế |
| `A4` | Truy được báo cáo đến đúng run, ref và đối tượng | `E-101` đến `E-107`, phạm vi bỏ qua rõ | Đạt trong phạm vi dữ kiện giả định |
| `A5` | Bảo đảm yêu cầu giữ hồ sơ 180 ngày có chứng từ | `E-108` với danh mục artifact, digest và vai trò sở hữu | **Chưa đạt** |
| `A6` | Người nhận xử lý đúng thẻ quyết định | Biên bản diễn tập gắn `RB-SV-2` | Chờ người học hoàn thành |
| `A7` | Rõ phần việc và tồn đọng sau tiếp nhận | Biên bản, vai trò, hạn quy ước, điều kiện đóng | Có mẫu; phải điền kết luận, không tự ký |

Các kết quả “đạt” trong bảng là tính nhất quán của dữ kiện tình huống. Không có mục nào xác nhận một kho, dịch vụ hoặc quyền thật đã được kiểm tra.

### Kịch bản diễn tập

Bên giao đóng vai người giải thích bộ hồ sơ. Người nhận tự đọc chỉ mục và ghi lại căn cứ. Một người quan sát ghi điều nào còn phụ thuộc lời nói ngoài tài liệu. Nếu học cá nhân, có thể lần lượt đọc ba vai trò trên giấy, không tự cho rằng diễn tập độc lập đã diễn ra.

**Vòng 1: nhận diện bộ bàn giao.** Người nhận chỉ ra wheel thuộc nguồn nào, báo cáo nào đánh giá nguồn, báo cáo nào liên kết nguồn với artifact và danh mục cấu hình nào đi cùng. Câu trả lời chỉ nêu “bản 1.4.0” chưa đủ.

**Vòng 2: ba thẻ tình huống độc lập.** Không cộng dồn chúng thành một sự cố:

1. **Thẻ X:** bảng `E-102` ghi digest `<SHA256_WHEEL_140>`, nhưng nhãn gói được đề nghị tiếp nhận ghi `<SHA256_WHEEL_OTHER>`. Tên tệp và version giống nhau.
2. **Thẻ Y:** bên giao đề nghị kết luận hồ sơ đầy đủ ngay vì `E-103` đạt; `E-108` vẫn thiếu và artifact CI mẫu chỉ còn đến `T0 + 7 ngày`.
3. **Thẻ Z:** người nhận được đề nghị chọn bản `1.3.2` làm phương án quay lui vì còn artifact cũ; dữ liệu đang được mô tả ở revision `SVDB-18`.

Với mỗi thẻ, người nhận ghi: kết luận, mã runbook, bằng chứng được dùng, điều còn thiếu và vai trò sở hữu. Không thực hiện biện pháp kỹ thuật nào.

**Vòng 3: chứng từ bổ sung trên giấy.** Người hướng dẫn đưa dữ kiện mới, chỉ áp dụng cho vấn đề lưu giữ trong thẻ Y:

> Bản ghi giả định `ARCH-SV-140-01` liệt kê `ART-SV-140-W`, `ART-SV-140-S`, `ART-SV-140-I`, `EVID-SV-140` và các placeholder digest tương ứng đúng manifest. Bản ghi nêu thời hạn đến `T0 + 180 ngày`, vai trò nền tảng sở hữu, vai trò phát hành và người nhận hồ sơ cùng xác nhận trong mô hình bài tập. Revision hồ sơ mới là `HO-SV-140-R2`; `E-108` tham chiếu bản ghi này. Không có thay đổi nguồn, artifact, hợp đồng hay cấu hình.

Người học quyết định tiêu chí nào được đóng nhờ dữ kiện mới. Không coi chứng từ lưu giữ là cách giải quyết chênh lệch digest của thẻ X hoặc tương thích chưa biết của thẻ Z.

### Mẫu biên bản có kết luận đúng phạm vi

```text
Biên bản mô phỏng: ACCEPT-SV-140-R2
Bộ hồ sơ được xét: HO-SV-140-R2
Ứng dụng / nguồn: soviec 1.4.0 / <COMMIT_SV_140>
Phạm vi: đánh giá tài liệu và diễn tập quyết định trên giấy

Vai trò người nhận: Người nhận bảo trì
Căn cứ: A1-A7; kết quả diễn tập; E-108 và ARCH-SV-140-01
Kết luận mẫu sau khi diễn tập đạt:
  Chấp nhận bộ hồ sơ giả định cho mục đích học tập.
  Không xác nhận quyền, artifact hoặc môi trường thật.
  Không cho phép triển khai, thay đổi dữ liệu hay khôi phục.

Giới hạn tiếp tục giữ:
  Chưa có bằng chứng cho ứng dụng 1.3.2 với SVDB-18.
  Lập lịch báo cáo định kỳ không thuộc phiên bản 1.4.0.

Điểm cần bổ sung nếu chuyển thành bàn giao thực:
  Định danh đầy đủ, chứng từ nguồn gốc và tính toàn vẹn được xác minh;
  bằng chứng quyền và môi trường trong phạm vi được ủy quyền;
  quyết định chấp nhận thực tế của các vai trò có thẩm quyền.

Xác nhận: <VAI_TRO_BEN_GIAO> / <VAI_TRO_NGUOI_NHAN>
Thời điểm: <MOC_DIEN_TAP>
```

Đây là mẫu, không phải chữ ký hay hành động chấp nhận đã diễn ra. Trước dữ kiện bổ sung, kết luận phải ghi “đã nhận bản nháp, chưa đạt `A5`, chưa kết thúc bàn giao hồ sơ”. Sau khi có bổ sung, chỉ đóng `A5`; `A6` vẫn cần kết quả diễn tập của người học.

### Đầu ra đầu-cuối và phân tích thiết kế sản phẩm mẫu

Bộ sản phẩm mẫu hoàn chỉnh gồm manifest, bản đồ kho, các bảng hợp đồng/cấu hình, danh mục `E-101` đến `E-108`, `RB-SV-2` và mẫu `ACCEPT-SV-140-R2` ở trên. Chúng là hồ sơ tĩnh để đọc, không phải một ứng dụng hoặc gói phát hành được đính kèm.

| Chặng xét hồ sơ | Đầu vào trong bài | Đầu ra quyết định mẫu |
|---|---|---|
| Nhận bản đầu | `HO-SV-140-R1`, `E-108` thiếu | Ghi nhận bản nháp, mở `GAP-RET-01`, chưa đạt `A5` |
| Đọc ngoại lệ độc lập | Thẻ X, Y, Z và `RB-SV-2` | Ghi riêng quyết định về định danh, lưu giữ, tương thích; không gộp thành một sự cố |
| Nhận bổ sung lưu giữ | `ARCH-SV-140-01`, revision `R2` | Đóng riêng khoảng trống `A5` trong mô hình giấy |
| Kết luận sau diễn tập đạt | Kết quả `A6`, biên bản đủ `A7` và các căn cứ còn lại | Dùng mẫu chấp nhận hồ sơ, tiếp tục giữ giới hạn chưa xác nhận vận hành |

Ba lựa chọn thiết kế quan trọng:

1. **Nối bằng định danh thay vì sao chép nội dung:** ref nguồn, artifact ID, digest và run được giữ riêng để người nhận phát hiện báo cáo thuộc nhầm đối tượng. Manifest có vai trò chỉ mục; nó không tự chứng nhận nguồn gốc hoặc chất lượng.
2. **Tách revision hồ sơ với revision sản phẩm:** `R2` bổ sung bằng chứng lưu giữ nhưng giữ nguyên `1.4.0`, nguồn, hợp đồng và cấu hình. Người nhận biết chính xác kết luận nào được xét lại mà không suy ra có sản phẩm mới.
3. **Tách người chuẩn bị khỏi vai trò chấp nhận:** biên bản nêu căn cứ, giới hạn, điểm dừng và người có trách nhiệm. Điều này tránh biến một mẫu điền sẵn thành chữ ký người nhận hoặc thành quyền vận hành.

**Nhánh ngoại lệ:** nếu sau bổ sung lưu giữ vẫn có chênh digest như thẻ X, chỉ được đóng vấn đề lưu giữ; artifact có định danh lệch vẫn chưa được chấp nhận theo `RB-01`. Nếu chưa có kết quả `A6`, giữ trạng thái chờ diễn tập dù `A5` đã đóng. Hai trường hợp này không đòi hỏi thao tác với hệ thống nào.

## Bài thực hành

Chỉ sử dụng dữ kiện trong bài. Không mở kho hoặc tìm hệ thống Sổ Việc; các tài sản này không có thật.

### Bốn bài độc lập, từ nhận diện đến tổng hợp

Mỗi bài tự dùng bộ dữ kiện được chỉ rõ dưới đây; không cần kết quả bài trước và không cộng dồn các thẻ độc lập.

1. **Chỉ mục bàn giao một trang, mức cơ bản.** Đầu vào: manifest `HO-SV-140-R1`, bản đồ `REPO-SV` và danh mục `E-101` đến `E-108` trong bài. Đầu ra: bảng bảy dòng ứng với nguồn, artifact, hợp đồng, cấu hình, run, evidence và biên bản; mỗi dòng nêu định danh, quan hệ tới mục khác và giới hạn bằng chứng. Giữ nguyên placeholder, không chỉ sao chép tên thư mục.
2. **Bảng khoảng trống lưu giữ, mức xử lý thiếu chứng từ.** Đầu vào: yêu cầu giữ hồ sơ đến `T0 + 180 ngày`, CI mẫu chỉ giữ đến `T0 + 7 ngày`, `E-108` thiếu, chưa có `ARCH-SV-140-01`. Đầu ra: một dòng `GAP-RET-01` có phát hiện, tác động, tiêu chí bị chặn, vai trò sở hữu, hạn quy ước, điều kiện đóng và điều không được suy luận. Không tính thiếu chứng từ là bằng chứng artifact đã mất.
3. **Ba phiếu quyết định, mức phân biệt ngoại lệ.** Đầu vào: ba thẻ X, Y, Z của vòng 2 và bảng `RB-SV-2`; mỗi thẻ là một ca riêng. Đầu ra: ba phiếu, mỗi phiếu có kết luận, mã runbook, căn cứ, phần thiếu, vai trò sở hữu và điểm dừng. Không dùng một câu “cần kiểm tra thêm” cho mọi thẻ; không đề nghị thao tác kỹ thuật.
4. **Biên bản trước và sau bổ sung, mức tổng hợp.** Đầu vào: bản đầu `R1` thiếu `E-108`, chứng từ vòng 3 tạo `R2`; riêng bài này giả định đã có kết quả diễn tập đạt `A6` và các thông tin trách nhiệm đủ `A7` trên giấy. Các thẻ X, Z không phải lỗi đang tồn tại của hồ sơ đang xét. Đầu ra: hai kết luận biên bản nêu revision, tiêu chí chưa đạt/được đóng, căn cứ, vai trò nhận và giới hạn tiếp nhận. Nêu thêm kết luận sẽ đổi thế nào nếu rút giả định đã đạt `A6`.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

**Bài 1.** Bảng chỉ mục có thể viết như sau; các quan hệ quan trọng hơn việc trình bày cùng một bố cục:

| Nhóm | Định danh và quan hệ | Giới hạn cần ghi |
|---|---|---|
| Nguồn | `REPO-SV` tại `<COMMIT_SV_140>` → `E-101` | `v1.4.0` giúp đọc, không thay ref cố định |
| Artifact | `ART-SV-140-W`, `ART-SV-140-S`, `ART-SV-140-I` → `E-102`, `PROV-SV-140` | Mỗi loại có digest riêng; placeholder chưa xác minh byte thật |
| Hợp đồng | `HTTP-SV-1.4`, `CLI-SV-1`, `MSG-SV-1`, `SVDB-18` → `E-104` | Không suy rộng sang `1.3.2` hoặc schema khác |
| Cấu hình | `CFG-SV-3` → `E-105` và vai trò sở hữu từng khóa | Mô tả yêu cầu, không xác nhận giá trị hay quyền thực tế |
| Run | `RUN-SV-140-A`, lần `1`, `<COMMIT_PIPELINE_140>` → nguồn và `E-101` đến `E-107` | Run hoặc lần thử khác cần căn cứ riêng |
| Evidence | `EVID-SV-140` và digest riêng → các báo cáo, `E-108` | `E-108` còn thiếu trong `R1`, không tự đánh dấu đầy đủ |
| Biên bản | `ACCEPT-SV-140-DRAFT` → `A1` đến `A7`, `RB-SV-2` | Nhận bản nháp, chưa kết thúc vì `A5` chưa đạt |

Các dòng nối đủ phiên bản–đối tượng–bằng chứng–kết luận, nên người nhận không phải đoán từ tên “1.4.0”.

**Bài 2.** Một dòng khoảng trống đạt yêu cầu có thể trình bày theo cột dọc để dễ đọc:

| Trường | Nội dung mẫu |
|---|---|
| Mã | `GAP-RET-01` |
| Phát hiện | Chưa có chứng từ đáp ứng giữ bộ hồ sơ đến `T0 + 180 ngày` |
| Tác động | Người nhận không có căn cứ bảo đảm tài liệu phát hành còn được giữ suốt thời hạn yêu cầu |
| Tiêu chí bị chặn | `A5`; không được kết luận hồ sơ phát hành đầy đủ |
| Vai trò sở hữu | Vai trò nền tảng; người nhận xác nhận phạm vi chứng từ |
| Hạn quy ước | Trước khi kết thúc bàn giao hồ sơ; không muộn hơn thời hạn giữ CI mẫu |
| Điều kiện đóng | Bản ghi lưu giữ nêu đủ bốn artifact, digest tương ứng, mốc giữ và vai trò xác nhận |
| Không suy luận | Không khẳng định artifact đã mất, bị hỏng hoặc ứng dụng lỗi |

Chênh lệch thời hạn là căn cứ chặn `A5`; chưa có chứng từ lưu giữ không chứng minh một sự cố đã xảy ra. Bốn đối tượng gồm wheel, sdist, ảnh runtime và gói bằng chứng.

**Bài 3.** Các phiếu phải đưa ra ba quyết định khác nhau:

| Thẻ | Kết luận và mã runbook | Căn cứ / phần thiếu | Vai trò và điểm dừng |
|---|---|---|---|
| X | Chưa chấp nhận artifact lệch định danh; `RB-01` | Manifest và `E-102` ghi `<SHA256_WHEEL_140>` khác nhãn `<SHA256_WHEEL_OTHER>`; thiếu giải trình nguồn gốc đúng đối tượng | Vai trò phát hành; không lấy tên tệp hoặc CI đạt để bù chênh digest |
| Y | Chưa kết thúc hồ sơ, `A5` chưa đạt; `RB-06` | Yêu cầu 180 ngày so với CI 7 ngày và `E-108` thiếu; cần chứng từ đủ đối tượng, digest, mốc giữ, vai trò | Vai trò nền tảng và người nhận; không thay chứng từ bằng lời hứa |
| Z | Không chấp thuận đề nghị dùng bản cũ khi thiếu căn cứ; `RB-04` | Ma trận và `E-107` chưa có bằng chứng cho `1.3.2`–`SVDB-18` | Vai trò dữ liệu và phát hành; không suy từ artifact cũ còn giữ thành tương thích hoặc quyền thay đổi |

X là vấn đề định danh, Y là thiếu bằng chứng lưu giữ, Z là khoảng trống tương thích. Không phiếu nào chứng minh ứng dụng chắc chắn hỏng.

**Bài 4.** Hai kết luận mẫu, không phải biên bản đã được ký:

- **Trước bổ sung:** xét `HO-SV-140-R1`, ghi `ACCEPT-SV-140-DRAFT`; vai trò người nhận bảo trì ghi đã nhận bản nháp, `A5` chưa đạt do thiếu `E-108`, chưa kết thúc bàn giao hồ sơ. Dù giả định `A6`, `A7` đã đạt, chúng không thay được chứng từ lưu giữ.
- **Sau bổ sung:** xét `HO-SV-140-R2`, dùng mẫu `ACCEPT-SV-140-R2`; căn cứ `E-108` và `ARCH-SV-140-01` đóng riêng `A5`. Với các giả định `A1`–`A4`, `A6`, `A7` đã đạt trên giấy, vai trò người nhận có thể ghi chấp nhận bộ hồ sơ mô phỏng. Vẫn không xác nhận quyền, artifact, môi trường hoặc quyền thay đổi hệ thống thật; giới hạn `1.3.2`–`SVDB-18` tiếp tục được công bố.

Nếu rút giả định đạt `A6`, kết luận sau bổ sung là “đã đóng `A5`, còn chờ kết quả diễn tập `A6`, chưa kết thúc hồ sơ”. Chứng từ lưu giữ không đánh giá năng lực đọc hiểu của người nhận.

**Tự đối chiếu thêm sau khi hoàn thành:**

- **Chuỗi truy vết đúng:** `HO-SV-140-R1` → `<COMMIT_SV_140>` → `RUN-SV-140-A` lần `1` → `E-102` và các artifact → hợp đồng, `CFG-SV-3`, các báo cáo → tiêu chí → kết luận. `R2` chỉ bổ sung chứng từ lưu giữ, không đổi nguồn hay sản phẩm.
- **Thẻ X:** chưa chấp nhận artifact, áp dụng `RB-01`. Cần giải trình định danh qua vai trò phát hành; không kết luận chỉ là lỗi đánh máy và không lấy CI đạt làm căn cứ bù trừ.
- **Thẻ Y trước bổ sung:** `A5` chưa đạt, áp dụng `RB-06`. Đã nhận bản nháp không phải đã hoàn tất bàn giao. Sau bổ sung, `ARCH-SV-140-01` đủ để đóng khoảng trống lưu giữ trong mô hình giấy theo dữ kiện đã cho.
- **Thẻ Z:** chưa có cơ sở chấp thuận phương án quay về bản cũ, áp dụng `RB-04`. Bằng chứng tương thích cặp `1.3.2`–`SVDB-18` còn thiếu; không có kết luận rằng bản cũ chắc chắn lỗi, cũng không có quyền thực hiện thay đổi.
- **Hai ca bỏ qua:** có lời giải thích giới hạn theo dữ kiện `E-107`; không tự coi số ca thành công là tổng số ca không có bỏ qua. Tổng số ca được nêu là 130, trong đó 128 thành công và 2 bỏ qua.
- **Cấu hình:** không điền giá trị bí mật, không đổi thời hạn giữ báo cáo 1–30 ngày thành thời hạn giữ hồ sơ phát hành 180 ngày.
- **Nghiệm thu:** các vai trò ký theo phần họ chịu trách nhiệm; không ký thay người nhận hoặc xác nhận quyền thật hay trạng thái vận hành thật.

Nếu lời giải chỉ đúng sau khi tác giả giải thích miệng một thông tin chưa có trong bài, hãy ghi rõ đó là thiếu sót của bộ hồ sơ. Giá trị của bàn giao là làm cho người tiếp nhận hiểu được mà không phải đoán ý tác giả.

</details>

## Lỗi thường gặp và cách sửa

| Lỗi thường gặp | Vì sao chưa đủ? | Cách thể hiện tốt hơn trong hồ sơ |
|---|---|---|
| Chỉ bàn giao branch `main` hoặc nhãn `latest` | Không cố định bộ nội dung đang xét | Ref nguồn cố định, artifact ID và digest riêng |
| Đưa một ảnh CI màu xanh | Không có phạm vi, ref hoặc đối tượng được đánh giá | Mã run, lần thử, báo cáo, phần bỏ qua và liên kết đến artifact |
| Ghi “đủ cấu hình trong tệp mẫu” | Không biết khóa bắt buộc, ưu tiên hay vai trò cung cấp | Danh mục có kiểu, phạm vi, nguồn và điều kiện thiếu |
| Dùng tệp môi trường thật làm tài liệu bàn giao | Lộ thông tin nhạy cảm và tạo bản sao khó quản lý | Placeholder, mã chứng từ, vai trò sở hữu và chính sách vòng đời |
| Xem `202` là báo cáo hoàn tất | Nhầm tiếp nhận yêu cầu với kết quả nghiệp vụ | Hợp đồng trạng thái job và điều kiện có `result_id` |
| Có artifact cũ thì ghi “đã có rollback” | Bỏ qua dữ liệu, thông điệp và cấu hình | Ma trận tương thích, giới hạn và vai trò quyết định |
| Xem cache là kho giữ bản phát hành | Mục đích và vòng đời khác nhau | Danh mục artifact và chứng từ lưu giữ riêng |
| Người giao tự đánh dấu người nhận đã đồng ý | Không có chấp nhận độc lập theo vai trò | Biên bản người nhận ghi rõ phạm vi và các điểm còn tồn |

Một cuộc bàn giao đáng tin cậy không cần tô mọi ô thành màu xanh. Nó cần chỉ ra chính xác **điều đã biết, điều chỉ được mô tả, điều còn thiếu và ai có thẩm quyền quyết định tiếp theo**.

## Câu hỏi tự kiểm tra

1. Digest và chứng từ nguồn gốc trả lời hai câu hỏi khác nhau nào? Vì sao cùng version chưa đủ để nhận diện artifact?
2. Vì sao `dependencies` trong metadata và snapshot phụ thuộc không thay thế nhau trong hồ sơ môi trường?
3. Khi hợp đồng trả `202` kèm `job_id`, điều gì đã được cam kết và điều gì chưa được cam kết về `result_id`?
4. Cache phụ thuộc, hồ sơ phát hành và báo cáo nghiệp vụ có thể dùng chung một kết luận về vòng đời lưu giữ không? Vì sao?
5. Ghi API dùng ASGI có xác định luôn một máy chủ cụ thể hoặc chứng minh worker báo cáo thuộc tiến trình API không?
6. “Chưa có bằng chứng tương thích” khác “đã chứng minh không tương thích” thế nào? Ai được ghi quyết định chấp nhận thay vì tác giả tự đánh dấu?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. **Digest hỗ trợ nhận diện nội dung; provenance mô tả nguồn và quá trình tạo đúng đối tượng.** Digest kỳ vọng cũng cần có nguồn đáng tin. Version là nhãn phát hành, không phải bảo đảm cùng byte hoặc cùng chủ thể tạo; bằng chứng chất lượng còn là một lớp riêng.
2. **Metadata mô tả yêu cầu phụ thuộc; snapshot mô tả lựa chọn cụ thể theo một hồ sơ môi trường.** Cùng khoảng phiên bản có thể cho các lựa chọn khác nhau. Snapshot phải nêu công cụ, phiên bản công cụ, nhóm phụ thuộc và môi trường để biết phạm vi của nó.
3. **`202` chỉ cam kết tiếp nhận yêu cầu theo hợp đồng mẫu.** Báo cáo còn có thể đang chờ, đang xử lý hoặc thất bại. `result_id` chỉ xuất hiện ở trạng thái `succeeded`, nên không được ghi “hoàn tất” từ riêng phản hồi tiếp nhận.
4. **Không.** Cache phục vụ tái sử dụng phụ thuộc; hồ sơ phát hành giữ bằng chứng cho quyết định tiếp nhận; báo cáo nghiệp vụ có chính sách dữ liệu riêng. Trong bài, 180 ngày của hồ sơ khác giới hạn 1–30 ngày của báo cáo, và CI 7 ngày chưa đủ chứng minh yêu cầu giữ hồ sơ.
5. **Không cho cả hai suy luận.** ASGI là giao diện giữa protocol server và ứng dụng, không phải tên máy chủ. Sổ Việc công bố worker riêng; muốn hiểu ranh giới phải đọc hợp đồng tiến trình và bằng chứng tương ứng, không suy từ nhãn ASGI.
6. **Thiếu bằng chứng để lại kết luận chưa biết; chứng minh không tương thích đòi hỏi căn cứ cho đúng cặp thành phần.** Cả hai có thể khiến chưa chấp thuận một đề nghị, nhưng lý do phải ghi đúng. Vai trò người nhận chấp nhận phần họ chịu trách nhiệm; bên giao không ký thay, và vai trò dữ liệu/phát hành đánh giá đề nghị thuộc phạm vi của họ.

</details>

## Checklist nghiệm thu

Đánh dấu bằng cách đối chiếu hồ sơ tĩnh trong bài. Ô đạt chỉ phản ánh chất lượng mô tả hoặc kết luận mô phỏng, không xác nhận thao tác kỹ thuật hay quyền thật.

- [ ] Chỉ mục nêu `REPO-SV`, ref nguồn cố định và version; không dùng branch hoặc tag làm định danh duy nhất.
- [ ] Wheel, sdist, ảnh runtime và gói bằng chứng có ID cùng placeholder digest riêng, thống nhất giữa manifest và danh mục sản phẩm.
- [ ] Bản ghi nguồn gốc và báo cáo chất lượng chỉ rõ đối tượng, ref, run, lần thử; không coi digest hoặc ảnh CI là bằng chứng thay cho cả hai lớp.
- [ ] Hồ sơ môi trường nêu CPython, nền tảng, snapshot phụ thuộc và ranh giới API ASGI/worker riêng; không coi wheel thuần Python là toàn bộ môi trường.
- [ ] Hợp đồng HTTP, CLI, dữ liệu, thông điệp có revision và giới hạn; ghi rõ `202`, điều kiện có kết quả và cặp tương thích chưa biết.
- [ ] `CFG-SV-3` nêu kiểu, bắt buộc/mặc định, thành phần dùng và vai trò sở hữu; không có bí mật thật, bản ghi người dùng hoặc xác nhận quyền chưa có căn cứ.
- [ ] `E-103` ghi đủ 128 thành công, 0 thất bại, 2 bỏ qua và liên kết giải thích `E-107`; không che phần ngoài phạm vi bằng nhãn “đạt”.
- [ ] `A5` chỉ được đóng khi chứng từ nêu đủ bốn đối tượng, digest, mốc `T0 + 180 ngày` và vai trò xác nhận; không dùng vòng đời báo cáo hoặc cache thay thế.
- [ ] Phiếu diễn tập X, Y, Z giữ độc lập, nêu đúng mã `RB`, phần thiếu, vai trò và điểm dừng; bổ sung lưu giữ không tự đóng chênh digest hoặc khoảng trống tương thích.
- [ ] Biên bản ghi revision, kết quả từng tiêu chí `A1`–`A7`, trạng thái `A6`, người nhận và giới hạn mô phỏng; không ghi chấp nhận thay người nhận hoặc suy thành cho phép vận hành.

## Kết luận

Bàn giao ứng dụng Python là bàn giao một bộ quan hệ có thể truy vết, không phải một tệp nén thật lớn. Mã nguồn giải thích ứng dụng được viết thế nào; artifact định danh sản phẩm được xét; hợp đồng và cấu hình mô tả điều kiện sử dụng; pipeline cung cấp bằng chứng có phạm vi; runbook và biên bản giúp người nhận quyết định đúng trách nhiệm.

Với Sổ Việc, quyết định đúng ban đầu là nhận bản nháp nhưng chưa kết thúc hồ sơ vì thiếu `E-108`. Sau bổ sung lưu giữ và diễn tập đạt, có thể chấp nhận **bộ hồ sơ giả định**. Không bước nào trong bài thay thế bằng chứng thực tế, ủy quyền hoặc quyết định tiếp quản vận hành.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu khái niệm và đối chiếu cách mô tả hồ sơ, không yêu cầu thực hiện hướng dẫn thao tác trên dịch vụ.

1. [PyPA: pyproject.toml specification](https://packaging.python.org/en/latest/specifications/pyproject-toml/)  
   Tra bảng `[build-system]`, metadata `[project]`, `requires-python`, `dependencies` và entry point CLI để nhận diện phần bàn giao của ứng dụng Python.
2. [PyPA: Wheel distribution format](https://packaging.python.org/en/latest/specifications/binary-distribution-format/)  
   Tra cấu trúc tên wheel, version và các tag; phân biệt định danh bản phân phối với mô tả đầy đủ môi trường.
3. [OpenAPI Initiative: OpenAPI Specification 3.1.1](https://spec.openapis.org/oas/v3.1.1.html)  
   Tra operation, request/response và mô tả cơ chế bảo mật của hợp đồng HTTP; đây là phiên bản được chốt cho tình huống.
4. [ASGI: Asynchronous Server Gateway Interface Specification](https://asgi.readthedocs.io/en/stable/specs/main.html)  
   Tra ranh giới server–application, scope và sự kiện nhận/gửi để mô tả đúng giao diện tiến trình khi bàn giao.
5. [GitHub Docs: Workflow artifacts](https://docs.github.com/en/actions/concepts/workflows-and-actions/workflow-artifacts)  
   Tra khác biệt artifact/cache và ý nghĩa chứng từ nguồn gốc gắn với workflow, kho, commit và sự kiện.
6. [GitHub Docs: Store and share data with workflow artifacts](https://docs.github.com/en/actions/tutorials/store-and-share-data)  
   Tra phần thời hạn giữ artifact và giới hạn của kho/tổ chức để phân biệt cấu hình lưu giữ với yêu cầu nghiệm thu có chứng từ.
