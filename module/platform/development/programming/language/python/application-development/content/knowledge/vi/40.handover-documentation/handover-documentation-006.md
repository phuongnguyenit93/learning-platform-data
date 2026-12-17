# Bàn giao phiên bản, artifact, pipeline, người phụ trách vận hành và tiêu chí xác nhận ứng dụng chạy được

> **Trọng tâm bài học:** nối phiên bản, artifact, pipeline, trách nhiệm vận hành và tiêu chí chấp nhận thành một hồ sơ bàn giao truy vết được. **Nguyên tắc cốt lõi:** chỉ kết luận cho đúng sản phẩm, môi trường và hành vi có bằng chứng; một dấu xanh của pipeline không thay thế việc nhận trách nhiệm và ký nhận theo từng cổng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Chỉ ra chính xác phiên bản mã nguồn và các gói phân phối thuộc một lần bàn giao.
- Phân biệt bằng chứng về tính toàn vẹn, nguồn gốc, kiểm thử và khả năng vận hành.
- Lập hợp đồng bàn giao gồm môi trường Python, phụ thuộc, CLI, API, tác vụ nền, dữ liệu và máy chủ WSGI hoặc ASGI phù hợp.
- Xác định người chịu trách nhiệm chính, dự phòng và quyền quyết định khi chưa đạt tiêu chí.
- Kết luận nhận, nhận có điều kiện hoặc chặn bàn giao từ những bằng chứng có phạm vi rõ ràng.

Một ứng dụng Python có thể đã vượt qua kiểm thử ở máy người viết nhưng vẫn chưa đủ điều kiện bàn giao: người nhận không biết lấy bản nào, không tái lập được môi trường, không phân biệt báo cáo của mã nguồn với báo cáo của gói phát hành, hoặc không có ai chịu trách nhiệm khi tác vụ nền ngừng xử lý.

Bài này thuộc phạm vi xây dựng và phát hành ứng dụng Python từ công cụ dòng lệnh đến dịch vụ web. Trọng tâm là biến kết quả phát triển, đóng gói, kiểm thử và vận hành thành một hồ sơ có thể đối chiếu. Hồ sơ phải nối được phiên bản với artifact, pipeline, môi trường, dữ liệu, người nhận vận hành và bằng chứng nghiệm thu.

> Toàn bộ ứng dụng, mã vai trò, mã hồ sơ, thời điểm và kết quả trong ví dụ là giả lập. Bài học chỉ yêu cầu đọc và đối chiếu bản ghi tĩnh. Không có dịch vụ thật, tài khoản thật, thông tin đăng nhập, yêu cầu HTTP, lệnh cài đặt, thao tác cơ sở dữ liệu hay pipeline cần thực thi. Kết luận đúng trong bài là kết luận về hồ sơ giả lập, không phải xác minh một ứng dụng thật đang chạy.

Người học nên biết vai trò của môi trường ảo, phụ thuộc trực tiếp và bắc cầu, wheel, mã định danh commit, báo cáo kiểm thử và quy trình CI/CD. Không cần biết một nền tảng CI cụ thể để hoàn thành bài.

## 1. Năm câu hỏi hồ sơ bàn giao phải trả lời

| Câu hỏi | Thông tin bắt buộc | Dấu hiệu hồ sơ chưa đủ |
|---|---|---|
| Bàn giao cái gì? | Tên ứng dụng, release ID, phiên bản, phạm vi thay đổi, giới hạn hỗ trợ | Chỉ ghi “bản mới nhất” |
| Lấy đúng bản bằng cách nào? | Danh mục artifact, mã định danh bất biến hoặc quy ước chống ghi đè, digest, nơi lưu, hạn lưu | Chỉ có tên tệp hoặc liên kết hết hạn |
| Bản đó hình thành thế nào? | Commit, bản định nghĩa pipeline, run ID, lần chạy lại, đầu vào và đầu ra từng cổng | Chỉ có ảnh dấu kiểm màu xanh |
| Ai vận hành và quyết định? | Vai trò nhận việc, người dự phòng, phạm vi trực, quyền dừng và đường chuyển cấp | Chỉ ghi “đội DevOps” |
| Dựa vào đâu nói chạy được? | Tiêu chí đo được, môi trường, dữ liệu mẫu, bằng chứng gắn đúng artifact và quyết định nhận | Chỉ ghi “đã test” |

Chuỗi truy vết nên đọc được theo cả hai chiều:

```text
Release ID
  -> phiên bản + commit + phiên bản pipeline
  -> run ID + attempt + bộ công cụ/phụ thuộc
  -> artifact ID + digest
  -> hồ sơ môi trường + cấu hình không bí mật + phiên bản dữ liệu
  -> bằng chứng chức năng/vận hành
  -> quyết định nhận + người chịu trách nhiệm
```

Sơ đồ dưới đây biểu diễn cổng quyết định của chuỗi đó, chỉ để đối chiếu hồ sơ tĩnh:

```mermaid
flowchart TD
    R["Release, phiên bản và commit"] --> P["Pipeline, run và attempt"]
    P --> A["Artifact ID và digest"]
    A --> E["Môi trường, phụ thuộc và dữ liệu"]
    E --> V["Bằng chứng CLI, API và worker"]
    V --> O["Xác nhận người nhận chính và dự phòng"]
    O --> G{"Đủ mọi cổng bắt buộc?"}
    G -->|Có| D["Biên bản nhận đúng phạm vi"]
    G -->|Không| B["Chặn và ghi điều kiện đóng"]
    B --> V
```

Từ một lỗi nghiệm thu, người nhận phải lần ngược được về đúng artifact. Từ một artifact, người nhận phải biết nó được phép dùng trong môi trường nào và dựa trên bằng chứng nào.

### Không đánh đồng các loại bằng chứng

- **Toàn vẹn:** các byte nhận được khớp digest trong bản kê đã tin cậy. Điều này không tự chứng minh nguồn gốc, không có lỗi hay chạy đúng.
- **Nguồn gốc:** biết artifact đến từ nguồn và quy trình nào. Một run ID trong văn bản chỉ là một tham chiếu; cần hồ sơ nguồn gốc hoặc cơ chế xác thực tương ứng nếu chính sách yêu cầu.
- **Chức năng:** những hành vi được nêu trong tiêu chí đã có kết quả phù hợp trên đúng đầu vào.
- **Vận hành:** người nhận biết phụ thuộc, cách quan sát, giới hạn, trách nhiệm và điều kiện khôi phục.

Một checksum tải cùng gói từ một nguồn chưa được tin cậy không tự tạo ra sự tin cậy. Cần bảo vệ cả bản kê và quy trình phê duyệt; nếu tổ chức dùng chữ ký hoặc attestation, hồ sơ phải ghi chính sách xác minh và kết quả. Attestation của GitHub có thể gắn thông tin workflow, repository và commit với artifact, nhưng vẫn không thay cho nghiệm thu chức năng. Xem [tài liệu workflow artifacts của GitHub](https://docs.github.com/en/actions/concepts/workflows-and-actions/workflow-artifacts).

## 2. Tình huống xuyên suốt: ứng dụng Sổ việc nội bộ

Nhóm học tập sở hữu ứng dụng hư cấu **Sổ việc nội bộ**. Ứng dụng quản lý các việc mẫu, cung cấp CLI thống kê, API đọc danh sách và worker xuất bản tóm tắt. Dữ liệu chỉ phục vụ học tập.

| Thành phần | Dữ kiện cố định của tình huống |
|---|---|
| Release đang bàn giao | `SV-1.8.0-R1`, phiên bản phân phối `1.8.0`, nhãn nguồn `v1.8.0` |
| Bản trước được giữ lại | `SV-1.7.4-R2`, dùng cho hồ sơ phương án quay lui |
| Package và module | Distribution `so-viec-noi-bo`; module import `so_viec` |
| Giao diện | CLI `so-viec`, ứng dụng web ASGI `so_viec.web:app`, worker xuất tóm tắt |
| Môi trường đích của hồ sơ | `SIM-LNX312-04`: Linux x86_64, CPython `3.12.8` |
| Phụ thuộc và máy chủ | Bản chốt `DEP-18` chứa tên, phiên bản và nguồn gói; hồ sơ `ENV-18` ghi máy chủ ASGI, hệ điều hành và thư viện hệ thống thực tế |
| Cơ sở dữ liệu | SQLite; phiên bản thư viện và cơ chế lưu bền nằm trong `ENV-18`; schema `12` |
| Dữ liệu mẫu | `DATA-03`: 3 việc, trong đó 2 việc đang mở và 1 việc hoàn tất |
| Tác vụ mẫu | `JOB-017`, xuất một bản tóm tắt cho `DATA-03`; gửi lại cùng mã không tạo thêm đầu ra |
| Thay đổi của bản `1.8.0` | Sửa nhãn thống kê CLI và bổ sung trường đọc trong API; không thay schema hoặc định dạng tác vụ |
| Phạm vi không cam kết | Không chứng minh khả năng chịu tải, tính sẵn sàng cao hoặc độ an toàn cho vận hành công khai |

Các phiên bản môi trường trên chỉ là dữ kiện giả lập cố định, không phải khuyến nghị dùng các phiên bản đó cho một dự án mới. Cụm “hỗ trợ Python” phải tách thành khoảng phiên bản khai báo và những phiên bản thực sự có bằng chứng nghiệm thu.

Trong tình huống, metadata khai báo `Requires-Python: >=3.12,<3.13`; bằng chứng chỉ ghi CPython `3.12.8` trên môi trường nêu trên. `Requires-Python` mô tả tính tương thích do gói khai báo và có thể được công cụ cài đặt sử dụng khi chọn bản; nó không phải báo cáo đã chạy thử mọi bản trong khoảng. Xem [đặc tả Core Metadata của PyPA](https://packaging.python.org/en/latest/specifications/core-metadata/#requires-python).

### Khóa phạm vi trước khi ký nhận

Biên bản cần ghi rõ đây là bàn giao **gói phát hành và hồ sơ vận hành cho môi trường mô phỏng**, không phải xác nhận triển khai production. CLI, API và worker đều thuộc phạm vi nên không được chỉ nghiệm thu API rồi suy ra toàn bộ ứng dụng đạt.

`R1` là lần lập gói hồ sơ của tình huống, không tự thay thế phiên bản package. Nếu sửa mã và tạo sản phẩm khác, phải tuân theo chính sách phiên bản của dự án. Nếu chỉ sửa lỗi chính tả trong tài liệu, có thể tăng revision tài liệu nhưng vẫn giữ liên kết đến artifact cũ. Không thay các byte trong một artifact đã phát hành rồi giữ nguyên định danh đã được người nhận phê duyệt.

## 3. Bàn giao phiên bản và artifact có thể nhận diện

### 3.1. Tên phiên bản không đủ để nhận diện sản phẩm

Một nhóm có thể tạo hai wheel cùng tên từ hai môi trường khác nhau. Nhãn Git cũng không thay thế việc lưu commit đích trong hồ sơ. Vì vậy cần chốt đồng thời:

1. Release ID và phiên bản package.
2. Commit đầy đủ mà pipeline sử dụng và tham chiếu nguồn được phê duyệt.
3. ID riêng của artifact, tên tệp, kích thước, digest và nơi lưu.
4. Run ID, attempt, phiên bản pipeline, bộ công cụ build và đầu vào phụ thuộc.
5. Danh mục tài liệu, dữ liệu mẫu, báo cáo và cấu hình đi cùng release.

Không dùng nhánh `main`, nhãn `latest` hoặc thư mục dùng chung có thể bị ghi đè làm bằng chứng duy nhất. Khi dùng container, cần chốt digest của image ngoài nhãn dễ đọc; khi dùng wheel, cần digest của chính tệp wheel. Một release có thể chứa nhiều artifact nên mỗi artifact cần định danh riêng.

### 3.2. Phân biệt gói Python với môi trường chạy

Wheel là dạng phân phối đã build; sdist chứa nguồn và metadata để phục vụ quá trình build. Wheel phù hợp để chuyển giao kết quả đóng gói, nhưng không nên mặc định coi nó là bản sao đầy đủ của Python, phụ thuộc, cấu hình và dữ liệu. Xem [giải thích định dạng package của PyPA](https://packaging.python.org/en/latest/discussions/package-formats/).

Bộ bàn giao trong tình huống gồm:

| Thành phần | Mục đích | Điều phải ghi |
|---|---|---|
| Wheel | Sản phẩm được các hồ sơ nghiệm thu sử dụng | `ART-W18`, tên tệp, digest, metadata package |
| Sdist | Lưu nguồn phân phối phục vụ đối chiếu | `ART-S18`, digest; không tự suy ra byte wheel có thể tái tạo y hệt |
| `DEP-18` | Chốt phụ thuộc cài đặt cho môi trường đích | Công cụ đọc bản chốt, phiên bản công cụ, trực tiếp/bắc cầu, marker và hash gói theo chính sách |
| `BUILD-18` | Chốt môi trường tạo gói | Build backend, frontend, phiên bản, cấu hình, nguồn gói và thông tin nền tảng |
| `ENV-18` và `CFG-18` | Mô tả môi trường và cấu hình vận hành | Python, máy chủ, thư viện hệ thống, cấu hình không bí mật và tham chiếu quyền |
| `DATA-03`, `DB-12` | Giải thích dữ liệu và schema dùng để nghiệm thu | Quyền sử dụng, số liệu kỳ vọng, schema, giới hạn mẫu |
| `CAT-18` | Danh mục đầy đủ tài liệu và bằng chứng | ID, revision, digest, vị trí, hạn lưu và bên được đọc |

`DEP-18` ở đây là mã hồ sơ giả lập, không phải tên một định dạng lock chuẩn. Khi bàn giao thật, phải ghi rõ định dạng và công cụ sử dụng; chỉ ghi “có requirements” không giải thích được các phụ thuộc bắc cầu đã được chốt hay chưa.

### 3.3. Bản kê bàn giao mẫu

Khối sau là **nội dung tài liệu minh họa**, không phải cấu hình triển khai hay workflow thực thi. Các chuỗi digest và commit lặp ký tự cố ý là dữ liệu giả lập; không phải giá trị đã đo từ tệp thật. Các ID tham chiếu là mục hồ sơ trong tình huống, không phải địa chỉ mạng.

```yaml
kind: simulated-handover-record
record_id: HO-SV18-01
record_revision: 1
simulation_only: true
release:
  id: SV-1.8.0-R1
  package_version: "1.8.0"
  source_tag: v1.8.0
  source_commit: "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  previous_release: SV-1.7.4-R2
  change_record: CHANGE-18
pipeline:
  definition_revision: PIPE-R6
  run_id: SIM-RUN-108
  attempt: 1
  build_environment_record: BUILD-18
  dependency_record: DEP-18
artifacts:
  - id: ART-W18
    filename: so_viec_noi_bo-1.8.0-py3-none-any.whl
    sha256: "1111111111111111111111111111111111111111111111111111111111111111"
    catalog_entry: CAT-18-W
  - id: ART-S18
    filename: so_viec_noi_bo-1.8.0.tar.gz
    sha256: "3333333333333333333333333333333333333333333333333333333333333333"
    catalog_entry: CAT-18-S
runtime:
  environment_record: ENV-18
  target_profile: SIM-LNX312-04
  python: "CPython 3.12.8"
  dependency_record: DEP-18
  dependency_record_sha256: "2222222222222222222222222222222222222222222222222222222222222222"
  config_record: CFG-18
  interface: ASGI
  application_object: so_viec.web:app
  schema_before: "12"
  schema_after: "12"
  migration: not_required_per_DB-12
ownership:
  release_role: REL-A
  primary_operations_role: OPS-A
  backup_operations_role: OPS-B
  data_role: DATA-A
  acceptance_role: ACC-A
acceptance:
  criteria_revision: AC-18-R1
  evidence_catalog: EV-18
  evidence_finished_at: "2030-04-18T08:30:00Z"
  review_at: "2030-04-18T09:00:00Z"
  decision: READY_FOR_RECORD_REVIEW
  decision_record: DEC-18-PENDING
retention:
  release_archive_record: ARCH-18
  retrievable_until: "2030-12-31T00:00:00Z"
  rollback_review_until: "2030-05-18T09:00:00Z"
```

Bản kê là điểm vào, không phải nơi chép mọi log và mọi thư viện. `CAT-18` phải cho biết vị trí và revision của những hồ sơ được tham chiếu. Đối với digest chưa có từ hệ thống thật, ghi “chưa có” và chặn cổng tương ứng; không dùng chuỗi giả lập của bài để lấp chỗ trống trong hồ sơ thực tế.

Ký hiệu `py3-none-any` trong tên wheel không cho phép bỏ qua việc kiểm tra metadata, phụ thuộc hoặc điều kiện hệ điều hành của toàn ứng dụng. Cũng không suy ra ứng dụng hỗ trợ mọi Python 3 chỉ từ tên đó.

### 3.4. Khả năng truy xuất và phạm vi chia sẻ

Danh mục artifact phải ghi rõ nơi lưu thuộc quyền quản lý của nhóm, bên nào được đọc, cách cấp quyền qua quy trình được duyệt và ngày hết hạn. Bàn giao quyền truy cập là một mục độc lập với bàn giao tên tệp. Không đặt token, khóa ký, mật khẩu, cookie hoặc chuỗi kết nối có bí mật vào bản kê, log hay ảnh chụp.

Chính sách của ví dụ giữ `ARCH-18` đến thời điểm nêu trong bản kê và bảo đảm thời gian lưu bao phủ cửa sổ xem xét quay lui. Đây là quyết định của tình huống, không phải mặc định của nền tảng CI. GitHub cho phép cấu hình thời hạn lưu artifact trong giới hạn của repository, organization hoặc enterprise; xóa workflow run cũng xóa artifact gắn với run đó. Vì vậy không coi liên kết CI là kho lưu vĩnh viễn. Xem [thời hạn lưu artifact](https://docs.github.com/en/actions/tutorials/store-and-share-data#configuring-a-custom-artifact-retention-period) và [artifact của run đã bị xóa](https://docs.github.com/en/actions/concepts/workflows-and-actions/workflow-artifacts#artifacts-from-deleted-workflow-runs).

## 4. Bàn giao pipeline như một chuỗi bằng chứng

### 4.1. Ghi đúng đầu vào và sản phẩm của từng cổng

Không cần đưa quyền chạy pipeline cho mọi người đọc tài liệu. Người nhận cần hiểu quy trình, điều kiện chặn và nơi xem bằng chứng phù hợp với quyền của mình.

Bản ghi sau là mô phỏng của `SIM-RUN-108`, attempt `1`, định nghĩa `PIPE-R6`. Tất cả thời điểm đều là UTC ngày giả lập `2030-04-18`.

| Cổng | Đầu vào được ghi | Đầu ra/hồ sơ | Kết luận trong bản ghi |
|---|---|---|---|
| Chốt nguồn | Commit `aaaa…` đầy đủ trong bản kê, `CHANGE-18` | `SRC-18`: commit và thay đổi đã duyệt | Đạt theo hồ sơ |
| Kiểm thử nguồn | Nguồn đã chốt, `DEP-18`, cấu hình kiểm thử | `TEST-18`: 176 ca đạt, 0 lỗi, 0 bỏ qua; kết thúc 08:10 | Đạt theo hồ sơ, chưa chứng minh wheel |
| Build | Nguồn đã chốt, `BUILD-18` | `ART-W18`, `ART-S18`, metadata và digest; 08:15 | Đạt theo hồ sơ |
| Đánh giá sản phẩm đóng gói | `ART-W18`, `DEP-18`, môi trường trống `SIM-LNX312-04` | `INSTALL-18`, `CLI-18`, `API-18`, `WORKER-18`, `DB-18`, `LIFE-18`; 08:30 | Đạt các tiêu chí được ghi |
| Lập kho và bàn giao | Danh mục sản phẩm, báo cáo, hướng dẫn vận hành | `CAT-18`, `ARCH-18`, biên bản quyền `ACCESS-18` | Sẵn sàng rà hồ sơ |
| Quyết định tiếp nhận | Các hồ sơ trên, tiêu chí `AC-18-R1`, xác nhận vai trò | `DEC-18` | Chưa ký nhận tại thời điểm bản kê mẫu |

Trong bảng, `aaaa…` chỉ là dạng viết gọn để đọc; chỉ trường commit đầy đủ trong bản kê được dùng làm khóa đối chiếu. Các báo cáo sản phẩm phải ghi cùng `ART-W18`, digest và bản chốt `DEP-18`. Nếu một báo cáo chỉ ghi “nhánh main”, không thể coi nó là bằng chứng của wheel này.

### 4.2. Những chi tiết dễ mất khi chỉ lưu dấu xanh

- Run thành công nhưng cổng cần thiết bị `skipped` chưa đủ để nhận.
- Cho phép bước lỗi nhưng tiếp tục chạy không biến bước đó thành đạt.
- Một lần chạy lại phải có attempt rõ ràng; không ghép báo cáo build lần 1 với báo cáo nghiệm thu lần 2 nếu không chứng minh cùng sản phẩm và đầu vào.
- Kiểm thử import từ checkout nguồn khác với kiểm thử package đã cài. Hồ sơ cài đặt cần cho thấy không vô tình lấy module từ thư mục nguồn của người phát triển.
- Cache giúp tiết kiệm thời gian, không phải kho artifact phát hành. Nhóm vẫn cần đầu ra có danh tính và thời hạn lưu riêng. GitHub cũng phân biệt hai mục đích này trong [tài liệu artifact và dependency caching](https://docs.github.com/en/actions/concepts/workflows-and-actions/workflow-artifacts#artifacts-versus-dependency-caching).
- Không build lại riêng một “bản tương đương” cho người nhận rồi dùng báo cáo của bản cũ. Nếu sản phẩm thay đổi, tạo chuỗi bằng chứng mới.

Nếu nền tảng CI cung cấp digest cho gói artifact bao ngoài, cần ghi rõ digest đó đo đối tượng nào, tránh nhầm với hash của wheel bên trong. Với cơ chế upload/download artifact trong tài liệu GitHub, digest không khớp được thể hiện bằng cảnh báo; chính sách của dự án vẫn phải quy định cảnh báo đó chặn bàn giao. Xem [cơ chế đối chiếu artifact của GitHub](https://docs.github.com/en/actions/tutorials/store-and-share-data#validating-artifacts).

Không tuyên bố “build tái lập từng byte” chỉ vì đã lưu lock file. Tuyên bố đó cần bằng chứng riêng về cùng đầu vào, công cụ, môi trường và sản phẩm đầu ra. Với mục tiêu bàn giao này, trước hết phải bảo đảm người nhận đang dùng chính artifact đã được đánh giá.

## 5. Bàn giao trách nhiệm vận hành, cấu hình và phương án dừng

### 5.1. Giao việc có người nhận và người dự phòng

Các mã dưới đây chỉ là vai trò hư cấu. Trong tổ chức thật, chúng phải liên kết đến danh bạ được quản lý và có xác nhận nhận trách nhiệm; không cần sao chép thông tin cá nhân vào tài liệu học tập hoặc tài liệu chia sẻ rộng.

| Vai trò | Chịu trách nhiệm | Bằng chứng phải có |
|---|---|---|
| `REL-A` | Chốt phiên bản, bộ artifact và độ đầy đủ hồ sơ | Xác nhận danh mục, thay đổi và nguồn gốc |
| `OPS-A` | Nhận vận hành CLI/API/worker trong phạm vi đã thỏa thuận | Xác nhận runbook, quyền xem hồ sơ, kênh nhận cảnh báo |
| `OPS-B` | Dự phòng khi `OPS-A` vắng mặt | Xác nhận có khả năng tiếp nhận, không chỉ được ghi tên |
| `DATA-A` | Đánh giá tương thích schema, lưu bền, backup/restore | Hồ sơ `DB-12`, phạm vi quay lui và mất dữ liệu chấp nhận được |
| `ACC-A` | Đối chiếu tiêu chí và ký quyết định nhận | Biên bản từng cổng và quyết định cuối |

Quy ước giả lập: khung nhận vận hành là 08:00–17:00 UTC trong ngày làm việc của nhóm. Nếu `OPS-A` không xác nhận sau 15 phút trong khung này, hồ sơ chuyển cấp cho `OPS-B`. Ngoài khung trực, không giả định có hỗ trợ 24/7 và không xếp lịch chuyển giao cần giám sát. Đây là giới hạn vận hành phải ghi ngay trong biên bản.

Cần phân biệt người thực hiện với người cho phép hành động. Ví dụ, `OPS-A` có quyền đề nghị dừng tiếp nhận việc mới khi phát hiện sai phiên bản; quyết định đổi release cần `REL-A`; quyết định phục hồi dữ liệu cần `DATA-A` theo thẩm quyền đã phê duyệt. Bài học không yêu cầu thực hiện hoặc gửi các đề nghị đó.

### 5.2. Hợp đồng cấu hình và giao diện chạy

Runbook không chỉ là một dòng khởi động. Tối thiểu cần mô tả:

- Python, nền tảng, phụ thuộc, máy chủ và entry point đã được dùng trong hồ sơ nghiệm thu.
- Các thành phần phải chạy riêng: CLI là tiến trình theo yêu cầu, API là dịch vụ nhận yêu cầu, worker là bộ xử lý việc nền. Chạy được một thành phần không mặc nhiên khởi động hai thành phần còn lại.
- Tên biến cấu hình, kiểu, bắt buộc/tùy chọn, giá trị không bí mật được duyệt và tham chiếu đến quy trình cấp bí mật. Không đưa giá trị bí mật vào ví dụ.
- Vị trí dữ liệu bền, quyền cần thiết, phiên bản schema, cách phân biệt dữ liệu mẫu với dữ liệu thật.
- Nơi quan sát trạng thái, mã tương quan, log đã che dữ liệu nhạy cảm, giới hạn dung lượng và người nhận cảnh báo.
- Điều kiện sẵn sàng nhận việc, trình tự dừng có kiểm soát, thời hạn chờ và xử lý việc đang chạy theo hợp đồng của ứng dụng.

Trong Python, lệnh CLI có thể được khai báo bằng `[project.scripts]`; tham chiếu dạng `so_viec.cli:main` nối tên module với callable. Ghi rõ tên lệnh được cài và tham chiếu tương ứng giúp tránh bàn giao một script chỉ tồn tại trong checkout. Xem [hướng dẫn tạo executable scripts của PyPA](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/#creating-executable-scripts).

Không dùng nhãn “web Python” để thay cho thông tin WSGI/ASGI. WSGI xác định giao diện giữa máy chủ/gateway và ứng dụng Python. Hồ sơ của một ứng dụng WSGI cần chỉ đúng callable và máy chủ tương thích, không tự dùng cấu hình ASGI cho nó. Xem [PEP 3333](https://peps.python.org/pep-3333/).

Sổ việc là ứng dụng ASGI, không bàn giao một giao diện WSGI thay thế. Vì ứng dụng trong ví dụ sử dụng lifespan để khởi tạo tài nguyên, hồ sơ yêu cầu ghi nhận `lifespan.startup.complete` và kết thúc có kiểm soát. Đặc tả ASGI phân biệt sự kiện hoàn tất khởi động với `lifespan.startup.failed`; việc một tiến trình tồn tại không chứng minh phần khởi tạo đã thành công. Xem [đặc tả ASGI lifespan](https://asgi.readthedocs.io/en/stable/specs/lifespan.html). Kết quả lifespan cũng chưa đủ để chứng minh nghiệp vụ API hoặc worker đúng.

### 5.3. Quay lui phải tính cả dữ liệu và việc đang xử lý

Với tình huống này, `DB-12` ghi schema trước và sau đều là `12`, định dạng dữ liệu và tác vụ vẫn tương thích với `1.7.4`. Đây là dữ kiện đã cho, không phải quy tắc rằng “không đổi schema thì luôn quay lui an toàn”.

Hồ sơ quay lui `RB-18` cần chỉ ra:

1. Artifact của bản trước, digest, phụ thuộc và cấu hình đi kèm; không chỉ ghi số phiên bản.
2. Bằng chứng tương thích dữ liệu và tác vụ giữa hai bản; phần nào chưa có bằng chứng phải nêu rõ.
3. Điều kiện dừng nhận thêm việc, tình trạng việc đang xử lý và trách nhiệm tránh mất hoặc xử lý trùng.
4. Điểm phục hồi dữ liệu, phạm vi backup, kết quả diễn tập phục hồi có sẵn trong hồ sơ và mức mất dữ liệu được người có thẩm quyền chấp nhận.
5. Ai được quyết định quay lui, ai thực hiện, tiêu chí xác nhận sau quay lui và nơi ghi kết quả.

Không đồng nhất việc thay gói cũ với phục hồi cơ sở dữ liệu. Khôi phục snapshot có thể làm mất dữ liệu phát sinh sau snapshot; đổi mã nguồn không tự đảo được migration. Nếu bản mới thay schema hoặc ý nghĩa dữ liệu theo cách không tương thích, cần phương án được duyệt như sửa tiến thay vì mặc định quay lui.

Trong bài này chỉ đối chiếu `RB-18` và hồ sơ tương thích, không thực hiện dừng dịch vụ, đổi gói, backup hoặc restore.

## 6. Thiết kế tiêu chí “ứng dụng chạy được” bằng bằng chứng

### 6.1. Tiêu chí phải kiểm chứng được và có giới hạn

Câu “API hoạt động bình thường” không cho biết hành vi kỳ vọng. Một tiêu chí tốt ghi đủ: **đối tượng + điều kiện + kết quả mong đợi + bằng chứng + người xác nhận**.

Quy ước của tình huống:

- `Đạt theo hồ sơ`: bản ghi hiện có đáp ứng tiêu chí đã nêu.
- `Không đạt`: có bằng chứng trái tiêu chí.
- `Thiếu bằng chứng`: chưa thể kết luận, không được đổi thành đạt.
- `Không áp dụng`: có lý do, phạm vi và người duyệt; không dùng để che việc chưa làm.

Để lập biên bản nghiệm thu thật, bằng chứng phải do người hoặc hệ thống được phép tạo ra và có khả năng truy vết. Các bản ghi giả lập ở đây chỉ luyện cách đọc hồ sơ.

### 6.2. Ma trận nghiệm thu `AC-18-R1`

| Mã | Tiêu chí chấp nhận trong tình huống | Bằng chứng tĩnh cần đối chiếu | Ai xác nhận |
|---|---|---|---|
| A1 | Package `1.8.0`, commit, run và digest khớp bản kê | `SRC-18`, metadata `ART-W18`, `CAT-18`, `SIM-RUN-108/1` | `REL-A`, `ACC-A` |
| A2 | Có kết quả cài wheel vào môi trường trống đúng profile, không lấy mã từ checkout | `INSTALL-18` ghi `ART-W18`, `DEP-18`, CPython `3.12.8`, vị trí import và kết quả cài | `ACC-A` |
| A3 | CLI đã cài trả phiên bản `1.8.0`; thống kê `DATA-03` cho tổng 3, mở 2, hoàn tất 1 và mã thoát 0 | `CLI-18` có đầu vào, đầu ra và định danh wheel | `ACC-A` |
| A4 | API ASGI hoàn tất khởi tạo; bản ghi đọc danh sách trả trạng thái 200, đúng 3 việc và phiên bản `1.8.0` | `API-18` và phần startup của `LIFE-18`; không dùng một ảnh HTTP 200 đơn lẻ | `ACC-A`, `OPS-A` |
| A5 | Schema `12`, đọc đúng dữ liệu mẫu, không có migration bắt buộc cho release này | `DB-18` đối chiếu `DB-12` và `DATA-03` | `DATA-A` |
| A6 | Worker xử lý `JOB-017` thành một đầu ra có số liệu 3/2/1; lần nhận lại cùng mã không tăng số đầu ra | `WORKER-18` chứa chuỗi nhận việc, hoàn tất, nhận lại và đối chiếu số đầu ra | `ACC-A`, `OPS-A` |
| A7 | Bản ghi dừng có kiểm soát không để việc mẫu ở trạng thái dang dở; tài nguyên khởi tạo được thu dọn | Phần shutdown của `LIFE-18`, trạng thái cuối của `JOB-017` | `OPS-A` |
| A8 | Có artifact bản trước, đánh giá tương thích và hồ sơ phương án phục hồi được duyệt | `RB-18`, bản kê `SV-1.7.4-R2`, xác nhận của `DATA-A` | `REL-A`, `DATA-A` |
| A9 | Người nhận chính và dự phòng đã xác nhận nhiệm vụ, quyền, khung trực và tài liệu | `ACK-OPS-18`, `ACCESS-18`, runbook đúng revision | `OPS-A`, `OPS-B` |
| A10 | Hồ sơ đầy đủ, truy xuất được đến hạn lưu, không có ngoại lệ chặn chưa đóng | `CAT-18`, `ARCH-18`, danh sách ngoại lệ và quyết định tiếp nhận | `ACC-A` |

`LIFE-18` chỉ nói về vòng đời trong phạm vi giả lập. A7 không tự chứng minh mọi tình huống mất điện, bị buộc kết thúc hoặc hỏng lưu trữ đều an toàn. A6 cũng chỉ có ý nghĩa nếu số đầu ra được đối chiếu; một dòng “job received” không đủ chứng minh hoàn tất hoặc chống xử lý trùng.

### 6.3. Một bằng chứng có cấu trúc

Ví dụ sau là một bản ghi nằm trong `EV-18`, không phải kết quả gọi API trong bài học:

```text
BẢN GHI GIẢ LẬP: API-18, revision 1
Loại hồ sơ: kết quả hành vi đã được mô phỏng sẵn
Đối tượng: ART-W18; digest: chuỗi 64 ký tự "1" trong bản kê
Nguồn tạo: SIM-RUN-108, attempt 1; pipeline PIPE-R6
Môi trường: SIM-LNX312-04; ENV-18; DEP-18; CFG-18
Dữ liệu: DATA-03, schema 12
Thời điểm kết thúc: 2030-04-18T08:28:00Z
Hành vi được ghi: đọc danh sách việc mẫu bằng giao diện API của ứng dụng
Kỳ vọng: trạng thái 200; 3 mục; phiên bản ứng dụng 1.8.0
Kết quả được cho: trạng thái 200; 3 mục; phiên bản ứng dụng 1.8.0
Kết luận phạm vi: phù hợp A4 phần đọc danh sách
Không bao phủ: startup/shutdown, worker, phân quyền, tải cao, production
Vai trò đối chiếu: ACC-A; trạng thái ký nhận: chưa ký
```

Báo cáo tốt còn có phần chi tiết đủ để người nhận kiểm tra cách đếm và kiểu dữ liệu nếu chúng thuộc hợp đồng API. Không cần sao chép toàn bộ log vào biên bản; có thể lưu bản tóm tắt kèm tham chiếu tới bằng chứng đã kiểm soát quyền truy cập và che dữ liệu nhạy cảm.

### 6.4. Độ mới của bằng chứng và thay đổi sau nghiệm thu

Chính sách giả lập của `AC-18-R1` yêu cầu các bằng chứng sản phẩm kết thúc trong vòng 24 giờ trước lần duyệt hồ sơ và không có thay đổi liên quan kể từ đó. Mốc 08:30 đến 09:00 ngày đã cho thỏa điều kiện thời gian. Đây là ngưỡng của tình huống, không phải tiêu chuẩn phổ quát.

Đủ mới theo đồng hồ vẫn có thể không còn phù hợp nếu wheel, phụ thuộc, cấu hình, máy chủ hoặc schema đã thay đổi. Khi đó phải xác định bằng chứng bị ảnh hưởng và yêu cầu người có thẩm quyền cập nhật hồ sơ; không tự giữ dấu đạt cũ. Ngược lại, một thay đổi chính tả tài liệu không nhất thiết làm mất hiệu lực mọi kết quả, nhưng phải có đánh giá phạm vi và revision tài liệu mới.

### 6.5. Quyết định nhận và ngoại lệ

Có thể dùng ba kết luận:

- **Nhận:** mọi cổng bắt buộc đạt, các vai trò nhận trách nhiệm, người duyệt ký đúng phạm vi môi trường.
- **Nhận có điều kiện:** chỉ còn ngoại lệ được chính sách cho phép, có đánh giá tác động, biện pháp hạn chế, chủ sở hữu và hạn đóng. Người nhận biết rõ giới hạn.
- **Chặn:** thiếu danh tính sản phẩm, sai digest/phiên bản, thiếu bằng chứng cổng bắt buộc, không có người nhận vận hành hoặc chưa đánh giá rủi ro dữ liệu.

Trong tình huống, A1–A10 đều là cổng bắt buộc. Không chấp nhận có điều kiện để bỏ qua các cổng này. Một lỗi trình bày tài liệu không làm thay đổi nghĩa có thể được quản lý riêng theo chính sách; nó không biến báo cáo thiếu thành báo cáo đạt.

Bản kê mẫu vẫn ghi `READY_FOR_RECORD_REVIEW`: các kết quả kỹ thuật được cung cấp trong hồ sơ, nhưng quyết định chưa được ký. Khi hoàn tất duyệt, biên bản phải có release ID, revision hồ sơ, kết luận từng cổng, ngoại lệ, vai trò phê duyệt và thời điểm. Không tự đổi trạng thái chỉ vì thấy pipeline thành công.

## 7. Sản phẩm mẫu: biên bản tiếp nhận hồ sơ đầu-cuối

**Đầu vào:** giữ nguyên release `SV-1.8.0-R1`, `ART-W18`, bản kê `HO-SV18-01` revision 1, `AC-18-R1` và môi trường mô phỏng đã mô tả. Để hoàn tất ví dụ, bộ dữ kiện giả lập bổ sung cho biết: `CAT-18` đối chiếu đủ các hồ sơ, `ACCESS-18` ghi quyền đọc của các vai trò; `ACK-OPS-18` có xác nhận của cả `OPS-A` và `OPS-B`; `ARCH-18` bảo đảm hạn lưu trong bản kê; `RB-18` có phê duyệt của `REL-A` và `DATA-A`. Các báo cáo sản phẩm đều gắn `ART-W18`, digest chuỗi 64 ký tự `1`, `SIM-RUN-108/1`, `DEP-18` và profile đúng. Không có thay đổi liên quan sau 08:30 hoặc ngoại lệ còn mở.

Người rà bắt đầu đối chiếu lúc 09:00 và hoàn tất lúc 09:05 UTC ngày giả lập `2030-04-18`. Từ bản kê đang chờ duyệt, họ nối danh tính sản phẩm với bằng chứng, đối chiếu từng cổng, kiểm tra trách nhiệm/quyền/hạn lưu, rồi lập sản phẩm dưới đây. Đây là **biên bản mẫu đã điền hoàn chỉnh từ dữ kiện được cho**, không phải chữ ký thật hay xác nhận đã triển khai.

**Biên bản giả lập `DEC-18`, revision 1**

| Trường | Nội dung chốt |
|---|---|
| Hồ sơ được duyệt | `HO-SV18-01` revision 1; danh mục `CAT-18`; tiêu chí `AC-18-R1` |
| Đối tượng | `SV-1.8.0-R1`; package `1.8.0`; `ART-W18`; digest chuỗi 64 ký tự `1`; commit đầy đủ trong bản kê |
| Phạm vi nhận | Gói phát hành và hồ sơ vận hành CLI/API ASGI/worker trên `SIM-LNX312-04`, CPython `3.12.8`, `DEP-18`, `ENV-18`, `CFG-18`, schema `12`, `DATA-03` |
| Ngoài phạm vi | Production, tải cao, sẵn sàng cao và các nền tảng/Python khác chưa có bằng chứng |
| Độ mới | Bằng chứng sản phẩm kết thúc 08:30; duyệt 09:00–09:05 cùng ngày; không đổi đầu vào liên quan; đạt cửa sổ 24 giờ |
| Tiếp nhận vận hành | `OPS-A` chính, `OPS-B` dự phòng; đã nhận tài liệu, quyền và quy tắc chuyển cấp; khung 08:00–17:00 UTC ngày làm việc |
| Lưu hồ sơ | `ARCH-18` đến `2030-12-31T00:00:00Z`; cửa sổ xem xét quay lui đến `2030-05-18T09:00:00Z` |
| Ngoại lệ | Không có ngoại lệ mở theo dữ kiện của ví dụ hoàn tất này |
| Kết luận | **Nhận theo hồ sơ giả lập**, giới hạn đúng phạm vi nêu trên |
| Xác nhận giả lập | `REL-A`, `DATA-A`, `OPS-A`, `OPS-B` xác nhận phần trách nhiệm; `ACC-A` chốt quyết định lúc `2030-04-18T09:05:00Z` |

| Cổng | Kết quả đối chiếu trong biên bản | Căn cứ |
|---|---|---|
| A1 | Đạt: danh tính nguồn/run/wheel nhất quán | `SRC-18`, bản kê, metadata và `CAT-18` |
| A2 | Đạt: hồ sơ cài đúng wheel/profile, không lấy mã checkout | `INSTALL-18` |
| A3 | Đạt: phiên bản `1.8.0`, số liệu 3/2/1, mã thoát 0 | `CLI-18` |
| A4 | Đạt: startup hoàn tất và API trả 200, 3 việc, đúng phiên bản | `LIFE-18`, `API-18` |
| A5 | Đạt: schema `12`, dữ liệu đúng, không cần migration | `DB-18`, `DB-12`, `DATA-03` |
| A6 | Đạt: `JOB-017` hoàn tất một đầu ra 3/2/1, nhận lại không tăng đầu ra | `WORKER-18` |
| A7 | Đạt: dừng có kiểm soát, thu dọn tài nguyên, việc mẫu kết thúc | `LIFE-18`, trạng thái cuối `JOB-017` |
| A8 | Đạt: có bản trước và đánh giá tương thích/phục hồi được duyệt | `RB-18`, bản kê `SV-1.7.4-R2` |
| A9 | Đạt: cả vai trò chính/dự phòng đã nhận trách nhiệm và quyền | `ACK-OPS-18`, `ACCESS-18`, runbook |
| A10 | Đạt: đủ danh mục, đúng hạn lưu, không còn cổng chặn | `CAT-18`, `ARCH-18`, bảng cổng và danh sách ngoại lệ |

**Ba lựa chọn thiết kế:**

1. Chốt bản kê và revision trước khi ký để không vô tình áp dụng quyết định cho một bộ hồ sơ đã sửa sau đó. Release ID dễ đọc luôn đi cùng artifact/digest bất biến.
2. Ghi kết luận từng cổng cùng căn cứ thay vì một ô “đã test”, vì CLI, API, worker, dữ liệu và trách nhiệm có thể đạt hoặc thiếu độc lập.
3. Ghi rõ giới hạn, khung nhận việc và hạn lưu ngay trong sản phẩm cuối, vì một kết quả kỹ thuật đúng không bảo đảm người nhận có quyền, có người trực hoặc còn lấy được artifact khi cần đối chiếu.

**Nhánh ngoại lệ độc lập:** nếu cùng bộ hồ sơ này nhưng `OPS-B` chưa xác nhận, A9 chuyển thành “Thiếu bằng chứng”, A10 chưa đủ điều kiện chốt và kết luận phải là **Chặn**. Giao `OPS-A` phối hợp `OPS-B` hoàn thiện xác nhận phạm vi/quyền/runbook, rồi để `ACC-A` đối chiếu lại phần bị ảnh hưởng trước khi lập revision quyết định mới; không tự ghi nhận thay vai trò dự phòng. Nhánh này không được cộng vào biên bản đã giả định đầy đủ ở trên.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Ghi “bản mới nhất”, chỉ đưa tên wheel hoặc nhãn `latest` | Tham chiếu có thể đổi; người nhận không biết sản phẩm nào đã được duyệt | Sai: chỉ `1.8.0` → Đúng: release ID + artifact ID/digest + commit + run/attempt trong bản kê đã kiểm soát |
| Dùng 176 ca kiểm thử nguồn để đánh dấu đạt CLI/API của wheel | Bỏ qua ranh giới nguồn và gói đã cài; lỗi đóng gói hoặc nhầm import có thể không được phát hiện trong hồ sơ | Đối chiếu `INSTALL-18`, `CLI-18`, `API-18` gắn đúng `ART-W18`, môi trường và dữ liệu; thiếu thì giữ cổng tương ứng chưa đạt |
| Thấy API trả 200 rồi kết luận startup, worker và dừng đều an toàn | Một hành vi đọc không bao phủ vòng đời hay xử lý nền | Tách A4, A6, A7; yêu cầu bản ghi startup/shutdown và số đầu ra worker đúng hợp đồng, không suy diễn từ ảnh API |
| Ghi `OPS-B` trong danh sách nhưng không có xác nhận | Nhầm việc chỉ định với việc nhận trách nhiệm; lúc người chính vắng không có bằng chứng người thay đã sẵn sàng | Giữ A9 thiếu bằng chứng đến khi `ACK-OPS-18` xác nhận vai trò dự phòng, quyền, tài liệu và quy tắc chuyển cấp |
| Dùng liên kết CI hết hạn trước thời hạn hồ sơ yêu cầu | Nhầm kho tạm với lưu trữ phát hành; mất khả năng đối chiếu hoặc quay lui | Đối chiếu hạn lưu `CAT-18`/`ARCH-18` với cả hạn bàn giao và cửa sổ quay lui; nếu không đủ thì chặn A10, lập điều kiện đóng về kho/quyền/hạn lưu |
| Giữ dấu đạt sau khi đổi phụ thuộc hoặc coi đổi gói là khôi phục dữ liệu | Bằng chứng cũ có thể không còn phù hợp; dữ liệu phát sinh có thể bị mất khi phục hồi | Đánh giá tác động theo `DEP-18`, `ENV-18`, schema và định dạng tác vụ; xác định bằng chứng phải cập nhật cùng phê duyệt `DATA-A`, không tái dùng dấu đạt chỉ vì phiên bản package không đổi |

## Bài thực hành

Các bài dưới đây độc lập, tăng từ đối chiếu danh tính đến quyết định tổng hợp. Chỉ lập bảng hoặc viết câu trả lời từ dữ kiện tĩnh; không chạy lệnh, dịch vụ, kiểm thử hay pipeline.

### Bài 1. Lập khóa truy vết tối thiểu

Đầu vào: phiếu ghi release `SV-1.8.0-R1`, package `1.8.0`, commit chuỗi 40 ký tự `a`, `PIPE-R6`, run `SIM-RUN-108`, attempt `1`, wheel `ART-W18` với digest chuỗi 64 ký tự `1`. Có hai dòng báo cáo: X ghi đủ `ART-W18` và digest đúng; Y chỉ ghi “nhánh main, bản mới nhất”.

Yêu cầu: viết một dòng khóa đối chiếu từ release đến wheel và bảng hai dòng quyết định báo cáo nào nhận diện được sản phẩm. Không kết luận chức năng chỉ từ kết quả này.

### Bài 2. Bằng chứng còn mới nhưng đổi đầu vào

Đầu vào: báo cáo sản phẩm dùng `ART-W18`, `DEP-18`, `ENV-18`, `CFG-18`, kết thúc 08:30; duyệt 09:00 cùng ngày giả lập. Lúc 08:45, phiếu môi trường được đổi sang `DEP-19`; chưa có đánh giá tác động hoặc bằng chứng cho bộ phụ thuộc mới. Các dữ kiện khác giữ nguyên.

Yêu cầu: kết luận riêng điều kiện thời gian và điều kiện phù hợp đầu vào; liệt kê nhóm cổng A2–A7 cần được đánh giá ảnh hưởng, vai trò xử lý và điều kiện để duyệt tiếp. Không tự giả định `DEP-19` tương đương `DEP-18`.

### Bài 3. Quyền nhận và giới hạn thời gian

Đầu vào: A1–A8 được cho là đạt theo hồ sơ; `OPS-A` đã nhận, `OPS-B` được chỉ định nhưng chưa xác nhận. `CAT-18` chỉ bảo đảm lấy artifact đến `2030-05-01T00:00:00Z`; không có `ARCH-18` khác. Bản kê yêu cầu hạn lưu đến cuối năm và cửa sổ xem xét quay lui đến `2030-05-18T09:00:00Z` như đã nêu.

Yêu cầu: lập hai dòng vấn đề cho A9 và A10, ghi hiện trạng, vai trò chịu trách nhiệm và điều kiện đóng. Chọn một kết luận nhận/nhận có điều kiện/chặn theo chính sách bắt buộc của tình huống.

### Bài 4. Quyết định từ một hồ sơ có sai lệch

Tiếp tục xét Sổ việc `SV-1.8.0-R1` với toàn bộ dữ kiện và cổng bắt buộc đã nêu. Đây là một bộ hồ sơ đề xuất thay thế để luyện phát hiện lỗi; không cộng dồn kết quả với bảng ví dụ đã đạt ở phần trước.

Các bản ghi tĩnh của bộ đề xuất cho biết:

1. Wheel bàn giao là `ART-W18`, phiên bản `1.8.0`, digest bằng chuỗi 64 ký tự `1`, đúng bản kê.
2. `TEST-18`: 176 ca đạt trên commit đúng; không lỗi hoặc bỏ qua.
3. Báo cáo CLI và API đều ghi `ART-W17`, phiên bản `1.7.4`, dù phần tiêu đề gói hồ sơ ghi `1.8.0`.
4. `WORKER-18`: chỉ có một sự kiện nhận `JOB-017`; không có trạng thái hoàn tất, số đầu ra hoặc dữ kiện nhận lại.
5. `INSTALL-18`, `DB-18`, `LIFE-18`, `RB-18` đủ thông tin và được cho là phù hợp tiêu chí tương ứng. Riêng phần startup trong `LIFE-18` không thay thế kết quả API ở mục 3.
6. `OPS-A` đã xác nhận nhận việc. `OPS-B` được liệt kê nhưng trường xác nhận còn trống.
7. `CAT-18` chỉ ghi liên kết artifact CI hết hạn lúc `2030-04-25T09:00:00Z`; không có bản lưu `ARCH-18`, trong khi chính sách yêu cầu truy xuất đến `2030-12-31T00:00:00Z`.
8. Bằng chứng sản phẩm kết thúc lúc `2030-04-18T08:30:00Z`, lần duyệt lúc 09:00 cùng ngày; không có thay đổi môi trường khác được ghi nhận.

Hãy làm trên giấy hoặc trong phần trả lời, không chạy ứng dụng:

- Xác định các cổng không thể đánh dấu đạt và phân biệt sai bằng chứng với thiếu bằng chứng.
- Chọn kết luận bàn giao. Giải thích vì sao 176 ca kiểm thử đạt chưa đủ.
- Viết bốn đầu việc khắc phục, mỗi việc có vai trò chịu trách nhiệm và điều kiện đóng rõ ràng.
- Viết một câu kết luận không khiến người đọc tưởng ứng dụng thật đã được xác minh.

<details>
<summary>Đáp án gợi ý bài thực hành 1–4</summary>

#### Bài 1

Khóa đối chiếu: `SV-1.8.0-R1` → package `1.8.0` + commit 40 ký tự `a` → `PIPE-R6` + `SIM-RUN-108/1` → `ART-W18` + digest 64 ký tự `1`.

| Báo cáo | Kết luận |
|---|---|
| X | Nhận diện được wheel trong dữ kiện được cho vì ID và digest cùng khớp; chưa đủ kết luận chức năng |
| Y | Thiếu khóa định danh bất biến nên chưa chứng minh thuộc wheel này; cần đối chiếu/cập nhật tham chiếu trước khi dùng |

#### Bài 2

Điều kiện thời gian đạt: 30 phút nằm trong 24 giờ. Điều kiện phù hợp đầu vào chưa đạt vì bằng chứng thuộc `DEP-18`, không phải `DEP-19`; độ mới không khắc phục sai phạm vi. Giữ kết luận nghiệm thu cho môi trường mới ở trạng thái chưa đủ bằng chứng. `REL-A` phối hợp `OPS-A` và `ACC-A` lập đánh giá tác động A2–A7 (cài đặt, CLI, API, DB, worker, vòng đời); `DATA-A` đối chiếu phần dữ liệu. Chỉ duyệt tiếp khi môi trường được chốt, các phần bị ảnh hưởng có hồ sơ phù hợp và phần không bị ảnh hưởng có lý do được duyệt. Không mặc định phải bỏ toàn bộ bằng chứng cũ hoặc mặc định tất cả vẫn đạt.

#### Bài 3

| Cổng | Hiện trạng, trách nhiệm và điều kiện đóng |
|---|---|
| A9 | Thiếu xác nhận dự phòng; `OPS-A` phối hợp `OPS-B` hoàn thiện xác nhận phạm vi, quyền và runbook trong `ACK-OPS-18` |
| A10 | Hạn lấy artifact kết thúc trước cả cửa sổ quay lui và hạn lưu yêu cầu; `REL-A` bổ sung phương án kho/quyền/hạn lưu phù hợp, `ACC-A` đối chiếu `CAT-18`/`ARCH-18` và việc đóng mọi cổng chặn |

Kết luận **Chặn**, vì A9/A10 bắt buộc; không dùng nhận có điều kiện để bỏ qua chúng, dù A1–A8 được cho là đạt.

#### Bài 4

**Các cổng có vấn đề:**

- **A3, A4:** bằng chứng CLI/API sai artifact và phiên bản. Kết quả của `1.7.4` không chứng minh hành vi của `1.8.0`, dù thời gian còn mới.
- **A6:** thiếu bằng chứng worker hoàn tất và xử lý lại cùng mã; chưa có dữ kiện để kết luận đầu ra đúng.
- **A9:** thiếu xác nhận của vai trò dự phòng. Có tên trong bảng chưa phải nhận trách nhiệm.
- **A10:** khả năng truy xuất không đáp ứng hạn lưu, đồng thời hồ sơ còn các cổng chặn chưa đóng.

A1 có thể đạt về đối chiếu danh tính wheel, nhưng không kéo theo A3 và A4. Các dữ kiện ở mục 5 chỉ cho phép giữ kết luận cho những cổng chúng trực tiếp bao phủ. Điều kiện thời gian ở mục 8 đạt, song không sửa được việc sai artifact.

**Kết luận:** chặn bàn giao theo `AC-18-R1`. 176 ca kiểm thử nguồn không thay thế bằng chứng CLI/API từ wheel đã đóng gói, worker và việc nhận vận hành.

| Đầu việc | Vai trò chịu trách nhiệm | Điều kiện đóng trong hồ sơ |
|---|---|---|
| Bổ sung bằng chứng CLI/API đúng sản phẩm | `REL-A` phối hợp `ACC-A` | Báo cáo mới liên kết `ART-W18`, digest đúng, dữ liệu/profile đúng và đủ kết quả A3/A4; báo cáo cũ được ghi rõ không áp dụng |
| Hoàn thiện hồ sơ worker | `OPS-A` phối hợp `ACC-A` | Có trạng thái hoàn tất, một đầu ra đúng 3/2/1 và kết quả nhận lại `JOB-017` không tăng đầu ra theo A6 |
| Chốt trách nhiệm dự phòng | `OPS-A`, `OPS-B` | `OPS-B` xác nhận phạm vi, quyền, tài liệu và quy tắc chuyển cấp trong `ACK-OPS-18` |
| Sửa phương án lưu trữ và duyệt lại | `REL-A` phối hợp `ACC-A` | Có hồ sơ kho thuộc quyền quản lý, quyền đọc và hạn lưu đáp ứng chính sách; `CAT-18` cập nhật; mọi cổng chặn được đóng trước khi ký |

Các đầu việc trên là yêu cầu hoàn thiện bằng chứng trong bài tập, không phải ủy quyền chạy CI hoặc thao tác trên hệ thống thật.

Câu kết luận phù hợp: “Bộ hồ sơ giả lập `SV-1.8.0-R1` chưa đạt tiêu chí tiếp nhận vì bằng chứng CLI/API sai sản phẩm, thiếu bằng chứng worker, thiếu xác nhận dự phòng và không đủ hạn lưu; bài tập chưa xác minh ứng dụng thật.”

</details>

## Câu hỏi tự kiểm tra

1. Vì sao digest khớp không tự chứng minh nguồn gốc hoặc chức năng của artifact?
2. `Requires-Python: >=3.12,<3.13` khác bằng chứng nghiệm thu CPython `3.12.8` như thế nào?
3. Vì sao phải ghi attempt khi một run được chạy lại, thay vì chỉ ghi run ID?
4. Sự kiện `lifespan.startup.complete` chứng minh điều gì và không chứng minh điều gì đối với API/worker?
5. Khi nào dùng “thiếu bằng chứng” thay cho “không đạt”, và hai trạng thái ảnh hưởng cổng bắt buộc ra sao?
6. Vì sao sửa lỗi chính tả tài liệu và thay byte của wheel không được xử lý như cùng một loại thay đổi?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Digest chỉ đối chiếu byte với bản kê tham chiếu. Nếu bản kê chưa tin cậy thì cả hai có thể cùng sai; nguồn gốc cần chuỗi tin cậy riêng, chức năng cần kết quả hành vi trên đúng artifact.
2. `Requires-Python` là khoảng tương thích do metadata khai báo; báo cáo chỉ cung cấp bằng chứng cho môi trường cụ thể đã ghi. Không mở rộng kết luận ra mọi bản trong khoảng khi chưa có bằng chứng.
3. Attempt phân biệt các lần thực hiện có thể khác kết quả/đầu vào trong cùng run. Bỏ attempt dễ ghép nhầm báo cáo build và nghiệm thu, làm đứt chuỗi truy vết về sản phẩm.
4. Nó ghi nhận ứng dụng báo hoàn tất giai đoạn startup trong giao thức lifespan. Nó không thay thế kết quả nghiệp vụ API, worker, dừng có kiểm soát hoặc khả năng chịu lỗi ngoài phạm vi hồ sơ.
5. Dùng “thiếu bằng chứng” khi chưa có đủ dữ kiện để kết luận; dùng “không đạt” khi đã có dữ kiện trái tiêu chí. Cả hai đều không cho phép thông qua cổng bắt buộc, nhưng điều kiện đóng khác nhau: bổ sung căn cứ còn thiếu hoặc xử lý sai lệch rồi đối chiếu lại.
6. Sửa chính tả có thể chỉ tăng revision tài liệu nếu đánh giá không đổi nghĩa; đổi byte wheel tạo sản phẩm khác cần danh tính và chuỗi bằng chứng phù hợp. Giữ nguyên định danh artifact đã duyệt sẽ khiến quyết định cũ bị áp cho đối tượng mới.

</details>

## Checklist nghiệm thu

Trước khi đưa hồ sơ cho bên nhận, đánh dấu đạt chỉ khi có mục hồ sơ tĩnh tương ứng:

- [ ] Xác định duy nhất release và từng artifact bằng ID/digest trong bản kê đã kiểm soát revision.
- [ ] Nối từng artifact với commit đầy đủ, phiên bản pipeline, run, attempt và bộ đầu vào; không ghép báo cáo của sản phẩm khác.
- [ ] Chốt Python, phụ thuộc, cấu hình, dữ liệu và giao diện WSGI/ASGI áp dụng; phân biệt khai báo tương thích với môi trường có bằng chứng.
- [ ] Đối chiếu bằng chứng đúng sản phẩm/môi trường/dữ liệu, trong hạn 24 giờ của tình huống và không có thay đổi liên quan chưa được đánh giá.
- [ ] Có kết luận riêng cho CLI, API, tác vụ nền và cơ sở dữ liệu theo A2–A6; không dùng một kết quả thay cả nhóm.
- [ ] Ghi xác nhận của người nhận chính, dự phòng, khung hỗ trợ và thẩm quyền dừng/quay lui trong hồ sơ trách nhiệm.
- [ ] Đối chiếu quyền truy xuất artifact/log/biên bản và hạn lưu bao phủ cả yêu cầu bàn giao lẫn cửa sổ quay lui; loại bỏ giá trị bí mật khỏi nội dung chia sẻ.
- [ ] Ghi rõ điều được nhận, điều chưa được chứng minh, ngoại lệ, vai trò xác nhận và thời điểm trong quyết định cuối.
- [ ] Đối chiếu startup/shutdown và lần nhận lại `JOB-017`: không có việc mẫu dang dở hoặc đầu ra tăng sai theo hợp đồng của tình huống.
- [ ] Chặn quyết định nếu bất kỳ A1–A10 còn sai hoặc thiếu; không dùng “không áp dụng” để bỏ qua cổng bắt buộc, không lấp thiếu bằng chứng bằng dữ liệu giả.

Hồ sơ bàn giao tốt cho phép người nhận nói một câu có căn cứ: **“Tôi nhận đúng sản phẩm này, trong môi trường và phạm vi này, dựa trên những bằng chứng này, với trách nhiệm vận hành đã được xác nhận.”** Một số phiên bản, một wheel và một dấu xanh riêng lẻ chưa tạo thành câu đó.

## Tài liệu tham khảo

- [PyPA — Core Metadata: Requires-Python](https://packaging.python.org/en/latest/specifications/core-metadata/#requires-python). Tra cứu ý nghĩa trường tương thích Python để không nhầm khai báo của package với bằng chứng môi trường đã nghiệm thu.
- [PyPA — Package formats](https://packaging.python.org/en/latest/discussions/package-formats/). Tra cứu vai trò wheel và sdist khi xác định sản phẩm bàn giao, phân biệt gói phân phối với môi trường chạy.
- [GitHub Docs — Workflow artifacts](https://docs.github.com/en/actions/concepts/workflows-and-actions/workflow-artifacts). Tra cứu vai trò artifact, nguồn gốc, khác biệt với cache và hệ quả xóa workflow run đối với khả năng lưu/truy xuất hồ sơ.
- [PyPA — Creating executable scripts](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/#creating-executable-scripts). Tra cứu entry point CLI được cài từ package để mô tả đúng giao diện trong runbook.
- [PEP 3333 — Python Web Server Gateway Interface](https://peps.python.org/pep-3333/). Tra cứu hợp đồng WSGI giữa máy chủ và ứng dụng khi ghi rõ loại giao diện nhận bàn giao.
- [ASGI — Lifespan Protocol](https://asgi.readthedocs.io/en/stable/specs/lifespan.html). Tra cứu các sự kiện startup/shutdown và giới hạn ý nghĩa của bằng chứng vòng đời ứng dụng ASGI.
