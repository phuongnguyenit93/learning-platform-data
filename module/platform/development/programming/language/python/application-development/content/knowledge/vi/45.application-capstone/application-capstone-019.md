# Dùng CI/CD kiểm tra mã, kiểu, bộ kiểm thử và artifact trước khi triển khai cùng bản đã duyệt

> **Trọng tâm bài học:** nối kiểm tra mã, kiểu và hành vi với đúng revision, rồi đối chiếu bằng chứng artifact, phê duyệt và yêu cầu chuyển tiếp theo cùng digest. **Nguyên tắc cốt lõi:** chỉ kết luận đủ điều kiện khi mọi gate bắt buộc, thẩm quyền và bối cảnh đều khớp; cùng phiên bản hoặc cùng nguồn không thay cho cùng sản phẩm đã duyệt.

## Mục tiêu học tập

- Phân biệt vai trò của kiểm tra mã, kiểm tra kiểu, kiểm thử nguồn và kiểm tra artifact qua từng trường hồ sơ.
- Thiết kế đồ thị phụ thuộc thể hiện đủ các gate bắt buộc và nhánh chờ hoặc chặn.
- Đối chiếu revision, đầu vào, digest, ảnh chụp bằng chứng và phê duyệt để đánh giá một yêu cầu cụ thể.
- Tính số ca đạt, bỏ qua và thu thập trong báo cáo giả lập mà không gộp sai các bộ kiểm tra.
- Xử lý trường hợp digest lệch, phê duyệt hết hạn hoặc cấu hình đích thay đổi bằng quyết định có căn cứ.
- Phân biệt kết luận đủ điều kiện promotion với bằng chứng đã thực hiện và đối chiếu sau thay đổi.


Trong đồ án ứng dụng Python, một thay đổi có thể đúng khi đọc mã nhưng sai khi đóng gói: thiếu tệp mẫu, thiếu phụ thuộc, sai điểm vào CLI hoặc nhập nhầm mã từ thư mục làm việc. Ngay cả khi mọi kiểm tra đều đạt, việc tạo lại gói sau phê duyệt vẫn có thể đưa một sản phẩm khác tới môi trường đích.

Bài này thiết kế chuỗi bằng chứng để trả lời ba câu hỏi: **đã kiểm tra gì, đã duyệt chính xác sản phẩm nào, yêu cầu phát hành có trỏ đúng sản phẩm đó không?** Trọng tâm là kiểm tra mã, kiểu, bộ kiểm thử và danh tính artifact, rồi chỉ cho phép chuyển tiếp artifact đã được duyệt.

> Phạm vi thực hành: chỉ phân tích sơ đồ và hồ sơ giả lập của ứng dụng do nhóm hư cấu sở hữu. Các khối YAML là dữ liệu bài tập, không phải cấu hình GitHub Actions, GitLab CI hay một bộ thực thi khác. Không tạo pipeline thật, không dùng tài khoản hoặc thông tin xác thực, không cài đặt, chạy mã, chạy kiểm thử, build hay triển khai. Mọi kết quả `success` bên dưới đều là dữ kiện giả lập, không phải kết quả đã thực thi.

## 1. Bối cảnh đồ án và các bất biến phát hành

Nhóm giả định sở hữu **ViecNho**, ứng dụng quản lý công việc có API ASGI, tác vụ nền và CLI quản trị. Các thành phần dùng chung gói Python, lớp nghiệp vụ và lớp truy cập cơ sở dữ liệu. Gói phát hành trong tình huống này là một OCI image đơn nền tảng `linux/amd64`, chứa ứng dụng, phụ thuộc và môi trường Python đã xác định. Phiên bản Python đích của hồ sơ là `3.12`; đây là dữ kiện của bài tập, không phải khuyến nghị phiên bản mới nhất.

Các định danh trong bài đều do bài tập đặt ra. Không có kho mã, registry hay môi trường sản xuất thật tương ứng.

### Phân biệt các thuật ngữ

| Khái niệm | Ý nghĩa trong bài | Không được suy ra |
|---|---|---|
| CI, tích hợp liên tục | Đánh giá một revision bằng các kiểm tra đã quy định | CI đạt không tự cấp phép phát hành |
| Continuous delivery | Chuẩn bị bản đủ điều kiện, có thể chờ quyết định phát hành | Không đồng nghĩa mọi thay đổi tự tới môi trường đích |
| Continuous deployment | Tự động chuyển tiếp khi mọi điều kiện chính sách đã thỏa mãn | Không có nghĩa bỏ điều kiện kiểm tra và phê duyệt |
| Artifact | Sản phẩm cụ thể của bước đóng gói, như wheel hoặc OCI image | Mã nguồn, log và artifact chạy được không phải cùng một thứ |
| Gate, cổng kiểm soát | Điều kiện bắt buộc để chuyển trạng thái | Một job có tên đẹp chưa chứng minh điều kiện đã được xét |
| Promotion | Chuyển quyền sử dụng một artifact đã có sang môi trường tiếp theo | Không tạo lại artifact từ nguồn |
| Provenance | Bằng chứng về nguồn và quá trình tạo sản phẩm | Không thay thế bằng chứng ứng dụng hoạt động đúng |

Trong thiết kế của ViecNho, bốn bất biến phải luôn đúng:

1. **Cùng nguồn:** kiểm tra nguồn và hồ sơ build cùng chỉ tới revision được chọn để phát hành, cùng đầu vào phụ thuộc và chính sách có liên quan.
2. **Cùng sản phẩm:** kiểm tra trên artifact, phê duyệt và yêu cầu promotion cùng chỉ tới một digest trong cùng phạm vi định danh.
3. **Đủ bằng chứng:** từng gate bắt buộc phải có kết quả hợp lệ và báo cáo truy vết được; thiếu báo cáo không được hiểu là đạt.
4. **Đúng thẩm quyền và đích:** phê duyệt còn hiệu lực, đúng vai trò, đúng môi trường và đúng ảnh chụp bằng chứng.

Một quy tắc đọc ngắn gọn là:

```text
ĐỦ ĐIỀU KIỆN PROMOTION
  = nguồn hợp lệ
  VÀ mọi gate bắt buộc đạt
  VÀ artifact khớp bằng chứng đã xác minh
  VÀ phê duyệt hợp lệ cho đúng artifact, bằng chứng và môi trường
  VÀ yêu cầu promotion giữ nguyên danh tính artifact
```

Đây là biểu thức thiết kế, không phải chương trình điều khiển phát hành.

## 2. Thiết kế đồ thị phụ thuộc thay vì chỉ xếp tên công việc

Sơ đồ dưới đây mô tả một chuỗi quyết định. Các nút “đóng gói”, “kiểm tra” và “promotion” chỉ là trạng thái khái niệm trong bài học.

```mermaid
flowchart TD
    S[Chọn revision và cố định đầu vào] --> L[Kiểm tra mã]
    S --> T[Kiểm tra kiểu]
    S --> U[Kiểm thử nguồn và hợp đồng]
    L --> G{Đủ gate nguồn?}
    T --> G
    U --> G
    G -->|Có| B[Hồ sơ đóng gói ứng viên một lần]
    G -->|Không| X[Dừng ứng viên]
    B --> A[Kiểm tra artifact theo digest]
    A --> E{Bằng chứng đầy đủ và nhất quán?}
    E -->|Không| X
    E -->|Có| R[Phê duyệt digest và ảnh chụp bằng chứng]
    R --> P{Yêu cầu còn khớp phê duyệt?}
    P -->|Không| H[Chờ hồ sơ hoặc phê duyệt mới]
    P -->|Có| M[Cho phép promotion cùng digest]
    M --> O[Biên nhận đối chiếu artifact và môi trường]
```

Các kiểm tra nguồn độc lập có thể được biểu diễn song song. Nút tổng hợp phải chờ **tất cả** đầu vào bắt buộc, không chỉ chờ job hoàn tất sớm nhất. Một job ghi báo cáo sau thất bại không được đóng vai trò cổng cho phép phát hành.

Trên GitHub Actions, `needs` diễn tả quan hệ phụ thuộc giữa các job; job phụ thuộc thông thường không tiếp tục khi đầu vào bắt buộc thất bại hoặc bị bỏ qua. Khi hiện thực hóa ở một dự án khác, điều kiện tổng hợp vẫn cần thể hiện đúng chính sách của nhóm, thay vì chỉ dựa vào màu của toàn workflow. [Tham chiếu cú pháp workflow chính thức](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#jobsjob_idneeds).

### Revision nào mới được dùng làm bằng chứng?

Một pull request có thể được kiểm tra trên revision khác với commit cuối cùng sau khi hợp nhất. Vì vậy hồ sơ phát hành phải chỉ ra **commit thực sự tạo ứng viên**, không lấy kết quả của một commit gần giống để thay thế. Khi commit, lock phụ thuộc hoặc cấu hình kiểm tra thay đổi, phải đánh giá lại phần bằng chứng chịu ảnh hưởng và lập ảnh chụp bằng chứng mới.

Với ma trận hỗ trợ nhiều môi trường, chính sách phải ghi rõ ô nào bắt buộc. Nếu tuyên bố hỗ trợ hai phiên bản Python thì một ô đạt không đại diện cho cả hai. Hồ sơ ViecNho ở đây chỉ xét một đích đã nêu; không tự nhận đã chứng minh khả năng tương thích đa nền tảng.

## 3. Ba tầng kiểm tra nguồn có vai trò khác nhau

### 3.1. Kiểm tra mã: tính nhất quán và lỗi theo quy tắc

Gate mã xem xét những vấn đề như import không dùng, tên chưa định nghĩa, quy tắc dễ sai và định dạng đã thống nhất. Ruff cung cấp linter với tập quy tắc có thể cấu hình; linter và formatter cần được nhận diện là các công cụ có mục đích khác nhau. [Tài liệu Ruff Linter](https://docs.astral.sh/ruff/linter/).

Trong hồ sơ phát hành, gate này cần lưu phạm vi tệp, cấu hình, phiên bản công cụ và số phát hiện còn tồn tại. “Không phát hiện lỗi” chỉ có nghĩa với tập quy tắc và phạm vi đó. Quét nhầm một thư mục rỗng không chứng minh toàn ứng dụng đạt.

Ở cổng đánh giá, kết quả nên phản ánh đúng revision đã được duyệt. Việc tự sửa mã rồi tiếp tục xét một revision cũ làm mất liên hệ giữa kiểm tra và nguồn. Thay đổi sửa lỗi cần trở thành thay đổi nguồn được xem xét theo quy trình của nhóm.

### 3.2. Kiểm tra kiểu: hợp đồng tĩnh giữa các thành phần

Với ViecNho, hợp đồng kiểu quan trọng nằm ở ranh giới API, hàm nghiệp vụ, repository và thông điệp tác vụ nền. Một giá trị có thể vắng mặt không nên bị coi như luôn tồn tại; kết quả bất đồng bộ không nên bị coi như kết quả đã hoàn tất.

Kiểm tra kiểu tĩnh như mypy không chứng minh mọi dữ liệu đầu vào hợp lệ lúc chạy. Hàm thiếu chú thích hoặc sự lan truyền của `Any` có thể làm giảm phần mã thực sự được kiểm tra. Hồ sơ đạt cần nêu cả phạm vi kiểm tra, cấu hình và các ngoại lệ đã được giải trình, không chỉ ghi “0 lỗi”. [Các giới hạn thường gặp trong tài liệu mypy](https://mypy.readthedocs.io/en/stable/common_issues.html#no-errors-reported-for-obviously-wrong-code).

Ví dụ đọc hợp đồng, không chạy mã:

| Ranh giới | Hợp đồng cần được mô tả | Rủi ro còn phải kiểm thử |
|---|---|---|
| Repository tìm công việc | Kết quả có thể là bản ghi hoặc không có | Không tìm thấy phải tạo phản hồi nghiệp vụ đúng |
| API nhận dữ liệu | Sau bước xác thực mới có mô hình nội bộ | Chuỗi rỗng, quyền truy cập, dữ liệu vượt giới hạn |
| Worker nhận thông điệp | Có định danh và phiên bản lược đồ | Thông điệp lặp, sai phiên bản, xử lý lại |
| CLI xuất báo cáo | Mô hình đầu ra được xác định | Mã thoát, nội dung lỗi, định dạng tệp |

Giảm phạm vi kiểu hoặc thêm ngoại lệ rộng làm thay đổi ý nghĩa của gate. Những thay đổi đó cần được xét như thay đổi chính sách, không phải bằng chứng rằng lỗi đã biến mất.

### 3.3. Bộ kiểm thử: hành vi quan sát được

Bộ kiểm thử giả định của ViecNho gồm:

- **Unit:** chuyển trạng thái công việc và quy tắc nghiệp vụ với dữ liệu tổng hợp.
- **Integration:** ánh xạ repository và giao dịch trên dữ liệu thử cô lập, được mô tả trong báo cáo giả lập.
- **Contract:** cấu trúc phản hồi API, thông điệp worker và hành vi công khai của CLI.

Không có thành phần nào được chạy trong bài học này. Người học chỉ xem báo cáo đã cho và kiểm tra xem báo cáo có đủ căn cứ hay không.

Mỗi báo cáo phải cho biết số ca thu thập, số ca thực sự đạt, thất bại, lỗi, bỏ qua và kỳ vọng thất bại. pytest phân biệt `skip`, `xfail` và `xpass`; chúng không phải các bằng chứng tương đương với việc yêu cầu nghiệp vụ đã được kiểm chứng thành công. Chính sách ViecNho không cho phép ca bắt buộc bị bỏ qua hoặc còn lỗi kỳ vọng. [Tài liệu pytest về skip và xfail](https://docs.pytest.org/en/stable/how-to/skipping.html).

Tương tự, không thu thập được ca nào là tình trạng cần điều tra, không phải “không có lỗi”. Tài liệu pytest quy định mã thoát `5` cho trường hợp không thu thập được kiểm thử; nhóm cần đọc cả trạng thái công cụ lẫn nội dung báo cáo. [Tài liệu mã thoát pytest](https://docs.pytest.org/en/stable/reference/exit-codes.html).

Một báo cáo coverage cao chỉ mô tả phạm vi thực thi theo cách đo đã chọn. Nó không chứng minh các assertion đúng hoặc đã bao phủ mọi quy tắc nghiệp vụ. Số ca kiểm thử không cần giữ nguyên mãi, nhưng việc giảm số ca phải được giải thích bằng thay đổi được duyệt, không mất dấu trong một bản tổng hợp chỉ ghi “đạt”.

## 4. Kiểm tra sản phẩm sẽ phát hành, không chỉ cây mã nguồn

### 4.1. Nguồn đúng vẫn có thể đóng gói sai

Những lỗi đóng gói điển hình của ứng dụng Python gồm thiếu package con, thiếu tài nguyên dữ liệu, sai khai báo entry point và thiếu phụ thuộc thời gian chạy. Kiểm thử từ checkout có thể vô tình nhập mã tại chỗ, nên chưa đủ để chứng minh gói đã phát hành chứa mọi thứ cần thiết.

Hồ sơ kiểm tra artifact của ViecNho do đó yêu cầu bằng chứng về import từ gói bên trong sản phẩm đóng gói, tài nguyên cần thiết, phiên bản ứng dụng, entry point API/worker/CLI và thông tin môi trường đích. Đây là yêu cầu đối với báo cáo giả lập, không phải hướng dẫn khởi động dịch vụ. Tài liệu pytest về tích hợp cũng phân biệt các cách tổ chức và kiểm thử gói đã cài với mã trong cây làm việc. [Good Integration Practices](https://docs.pytest.org/en/stable/explanation/goodpractices.html).

| Gate artifact | Bằng chứng cần có trong hồ sơ | Vì sao cần |
|---|---|---|
| Nội dung đóng gói | Danh sách thành phần và tài nguyên bắt buộc | Phát hiện thiếu tệp dù nguồn có đủ |
| Metadata | Tên gói, phiên bản, entry point, môi trường Python | Phát hiện khai báo sản phẩm sai |
| Hành vi tối thiểu | Báo cáo kiểm tra công khai trên chính digest ứng viên | Gắn hành vi với sản phẩm, không chỉ nguồn |
| Danh tính | Digest nhận được khớp digest hồ sơ | Phát hiện nhầm hoặc đổi sản phẩm khi chuyển giao |
| Nguồn gốc | Bằng chứng được xác minh, gắn nguồn và quy trình được tin cậy | Không chỉ tin một tên tệp hoặc nhãn |
| Tương thích đích | Đúng nền tảng, cấu hình và trạng thái lược đồ đã đánh giá | Cùng artifact vẫn có thể không phù hợp đích |

### 4.2. Commit, phiên bản, tag và digest không thay thế nhau

Một commit xác định trạng thái nguồn, không xác định duy nhất mọi byte đầu ra trong mọi lần đóng gói. Phiên bản như `1.4.0` là nhãn phát hành. Tag của image có thể được trỏ lại. Digest gắn với nội dung đối tượng được định danh. Docker mô tả sự khác biệt giữa tag có thể thay đổi và digest bất biến. [Tài liệu Docker về image digest](https://docs.docker.com/dhi/explore/security-concepts/digests/).

Trong bài này dùng hai giá trị giả lập:

| Ký hiệu | Giá trị digest giả lập | Phạm vi |
|---|---|---|
| `D_A` | `sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa` | Manifest OCI đơn nền tảng của ứng viên A |
| `D_B` | `sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb` | Manifest OCI khác, không được phê duyệt trong hồ sơ gốc |

Mỗi giá trị có 64 ký tự hex sau tiền tố; chúng chỉ là chuỗi minh họa, không phải hash được tính từ một image thật. Tất cả trường `digest_ref` bên dưới tham chiếu đúng bảng này. Việc hai bản cùng mang nhãn `1.4.0` không làm `D_A` và `D_B` trở thành một sản phẩm.

Cần so sánh đúng đối tượng: checksum của wheel, checksum của tệp lưu trữ log và digest manifest OCI thuộc các phạm vi khác nhau. Với image đa nền tảng, còn cần phân biệt digest index và manifest theo nền tảng. Hồ sơ hiện tại dùng một nền tảng để tránh sự mơ hồ đó.

Digest giúp kiểm tra sự đồng nhất nội dung, không tự chứng minh nguồn phát hành đáng tin hoặc phần mềm không có lỗi. Nếu cả artifact và chuỗi checksum đều đến từ nguồn chưa xác minh, việc chúng khớp nhau chưa đủ. Attestation cung cấp tuyên bố có chữ ký về nguồn gốc; bên nhận vẫn phải xác minh và đối chiếu nguồn, quy trình, revision theo chính sách của mình. [Tài liệu chính thức về artifact attestations](https://docs.github.com/en/actions/concepts/security/artifact-attestations).

### 4.3. Cố định đầu vào và phân biệt cache với sản phẩm phát hành

Hồ sơ nguồn cần nhận diện revision, lock phụ thuộc, công cụ đóng gói, phiên bản Python, nền tảng, cấu hình kiểm tra và định nghĩa quy trình. Với OCI image, thành phần nền cũng là đầu vào cần truy vết. Chỉ cố định số phiên bản ứng dụng không đủ mô tả tập đầu vào này.

Cache là tối ưu hiệu năng, không phải nơi xác nhận ứng viên đã duyệt. Cache cũ hoặc báo cáo thuộc revision khác không được dùng làm bằng chứng cho ứng viên hiện tại. Log, báo cáo kiểm thử và artifact cần có liên kết định danh rõ ràng, nhưng cũng không được gom chúng thành một digest rồi coi mọi đối tượng bên trong đương nhiên đã được kiểm chứng.

## 5. Sản phẩm mẫu: bộ hồ sơ phát hành tĩnh đầy đủ

Các trường dưới đây thuộc **lược đồ bài tập tự đặt**, không phải tiêu chuẩn của nhà cung cấp CI. `success`, `verified` và các số liệu là dữ kiện tổng hợp đã cho. Trong hệ thống thật, chúng phải do thành phần có thẩm quyền tạo và được đối chiếu từ bằng chứng gốc; sửa một trường YAML không tạo ra kết quả kiểm tra hoặc phê duyệt thật.

### 5.1. Đầu vào và hồ sơ kiểm tra

```yaml
fixture_kind: learning_record_only
fixture_id: VN-501
execution_enabled: false
application: ViecNho
candidate: C501
source:
  revision_ref: S1
  commit: cccccccccccccccccccccccccccccccccccccccc
  dependency_lock_ref: L1
  toolchain_ref: T1
  workflow_revision_ref: W1
  policy_ref: P1
artifact:
  digest_ref: D_A
  object_kind: oci-single-platform-manifest
  platform: linux/amd64
  python_target: "3.12"
  build_record_ref: B501
  built_from_revision_ref: S1
  dependency_lock_ref: L1
  toolchain_ref: T1
  workflow_revision_ref: W1
source_gate_record:
  id: E501
  revision_ref: S1
  dependency_lock_ref: L1
  toolchain_ref: T1
  workflow_revision_ref: W1
  policy_ref: P1
  code:
    status: success
    required_files: 42
    inspected_files: 42
    unresolved_findings: 0
  types:
    status: success
    required_modules: 36
    checked_modules: 36
    unexplained_exclusions: 0
  tests:
    status: success
    unit_passed: 110
    integration_passed: 24
    contract_passed: 8
    collected: 142
    failed: 0
    errors: 0
    skipped: 0
    xfailed: 0
    xpassed: 0
artifact_gate_record:
  id: E502
  digest_ref: D_A
  policy_ref: P1
  metadata_status: success
  required_resources_status: success
  packaged_behavior:
    status: success
    collected: 6
    passed: 6
    failed: 0
    errors: 0
    skipped: 0
    xfailed: 0
    xpassed: 0
    import_origin: packaged-application
  received_digest_ref: D_A
  provenance_verdict: verified
  provenance_binding:
    source_revision_ref: S1
    dependency_lock_ref: L1
    toolchain_ref: T1
    workflow_revision_ref: W1
    builder_ref: approved-builder-fixture
  target_compatibility_record_ref: TC501
```

Trong `P1`, danh sách bắt buộc gồm toàn bộ gate nguồn và artifact đã liệt kê; không có ngoại lệ cho lỗi hoặc ca bỏ qua. `T1` biểu diễn hồ sơ công cụ đã cố định, `L1` biểu diễn lock đã duyệt, `W1` là revision định nghĩa quy trình. Chúng là định danh hồ sơ, không phải giá trị digest khác để so trực tiếp với `D_A`.

Bản ghi `TC501` trong đề xác nhận đã đánh giá `linux/amd64`, cấu hình `CFG7` và trạng thái lược đồ `SC7` cho đích `production-fixture`. Bản ghi được lập cho `D_A`. Nó không cấp phép thay đổi cơ sở dữ liệu; bài này không có thao tác migration.

Đọc hồ sơ theo các liên kết:

1. `B501` nối `S1`, `L1`, `T1`, `W1` tới `D_A`; `E501` đánh giá chính bộ đầu vào nguồn này theo `P1`.
2. Số ca đạt ở nguồn là `110 + 24 + 8 = 142`, khớp số thu thập. Không cộng sáu ca artifact vào báo cáo nguồn vì chúng thuộc bộ kiểm tra khác.
3. `E502` xác nhận sáu ca trên sản phẩm đóng gói và các kiểm tra metadata/tài nguyên đều thuộc `D_A`.
4. Digest nhận được cũng là `D_A`. Phán quyết provenance giả lập xác nhận các ràng buộc đã nêu, không chỉ xác nhận “có một tệp chữ ký”.
5. `TC501` nối artifact với giả định của môi trường đích. Chỉ khi các liên kết này nhất quán mới lập ảnh chụp bằng chứng `EV501`.

### 5.2. Phê duyệt và yêu cầu promotion

`EV501` là hồ sơ bất biến theo quy ước bài tập, tham chiếu `B501`, `E501`, `E502`, `TC501` và `P1`. Nó giữ nguyên nội dung các bằng chứng được xét. Đây không chỉ là một nhãn có thể trỏ tùy ý sang báo cáo mới.

```yaml
fixture_kind: approval_and_request_only
execution_enabled: false
approval:
  id: AP501
  candidate: C501
  evidence_snapshot_ref: EV501
  policy_ref: P1
  approved_digest_ref: D_A
  target: production-fixture
  target_configuration_ref: CFG7
  target_schema_ref: SC7
  reviewer_ref: reviewer-B
  reviewer_role: release-reviewer
  triggered_by_ref: author-A
  reviewer_is_authorized: true
  approved_at: "2030-06-01T09:00:00Z"
  expires_at: "2030-06-01T12:00:00Z"
  revoked: false
request:
  id: PR501
  approval_ref: AP501
  evidence_snapshot_ref: EV501
  requested_digest_ref: D_A
  observed_received_digest_ref: D_A
  target: production-fixture
  target_configuration_ref: CFG7
  target_schema_ref: SC7
  evaluated_at: "2030-06-01T10:00:00Z"
  action: evaluate-eligibility-only
```

Toàn bộ thời điểm là dữ kiện hư cấu cố định và dùng UTC. Đánh giá tại `10:00` nằm trong khoảng hiệu lực `[09:00, 12:00)`. `P1` yêu cầu người duyệt có vai trò `release-reviewer`, khác người khởi tạo và chưa bị thu hồi quyền; hồ sơ cho sẵn xác nhận các điều kiện này. Không suy ra thẩm quyền từ một tên hiển thị.

Từ hai hồ sơ, kết luận là **PR501 đủ điều kiện promotion theo P1**. Kết luận này chưa có nghĩa đã triển khai. Đề chỉ cung cấp yêu cầu đánh giá, chưa cung cấp biên nhận thực hiện và đối chiếu môi trường sau thay đổi.

Trên một nền tảng CI thực tế, environment protection có thể giúp chặn job trước khi được phê duyệt. Ví dụ, GitHub quy định job tham chiếu environment phải tuân thủ quy tắc bảo vệ trước khi chạy hoặc truy cập secrets của environment; tính sẵn có phụ thuộc loại repository và gói dịch vụ. Hồ sơ “duyệt theo digest” trong bài là chính sách bổ sung của nhóm, không phải cam kết rằng nút duyệt của nền tảng tự ràng buộc tất cả các trường trên. [Tài liệu quản lý environment của GitHub](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments).

### 5.3. Phiếu kết luận hoàn chỉnh và phân tích thiết kế

Đầu vào của ca đầu-cuối là bộ VN-501, từ nguồn S1 tới PR501. Sản phẩm đầu ra là **phiếu đánh giá tĩnh DEC501** dưới đây. Phiếu dùng các dữ kiện giả lập đã cho, không tạo kết quả công cụ hoặc thực hiện yêu cầu phát hành.

| Thành phần phiếu DEC501 | Kết quả đối chiếu |
|---|---|
| Ứng viên và đầu vào | C501; S1, L1, T1, W1, P1 khớp giữa nguồn, build và gate nguồn |
| Bằng chứng nguồn | E501: mã 42/42 tệp, kiểu 36/36 module; 142/142 ca nguồn đạt, không có lỗi hoặc trạng thái bị P1 loại |
| Bằng chứng sản phẩm | B501 và E502 cùng D_A; metadata, tài nguyên đạt; 6/6 ca sản phẩm đạt; digest nhận khớp và provenance đã được xác minh theo dữ kiện |
| Bối cảnh đích | TC501 gắn D_A với production-fixture, linux/amd64, CFG7 và SC7 |
| Phê duyệt | AP501 gắn EV501 với D_A và đúng đích; reviewer-B có thẩm quyền, khác author-A; chưa thu hồi, còn hạn tại thời điểm xét |
| Yêu cầu và quyết định | PR501 giữ EV501, D_A, CFG7, SC7; lúc 10:00 UTC ngày 2030-06-01: đủ điều kiện promotion theo P1 |
| Giới hạn kết luận | Chưa có biên nhận thực hiện; không kết luận đã triển khai hoặc đã quan sát môi trường sau thay đổi |

Ba lựa chọn thiết kế giúp phiếu có thể được người khác rà soát:

1. **Giữ riêng từng tầng kiểm tra:** 142 ca nguồn và 6 ca artifact có phạm vi khác nhau. Tách chúng giúp phát hiện sản phẩm thiếu tài nguyên dù cây mã nguồn đạt.
2. **Ràng buộc đúng đối tượng bằng digest:** mọi vị trí dùng D_A theo phạm vi manifest OCI đơn nền tảng. Không dùng nhãn phiên bản để che một đối tượng khác.
3. **Gắn phê duyệt với ảnh chụp và bối cảnh:** EV501 giữ bộ bằng chứng đã xét; AP501 còn gắn CFG7, SC7 và thời hạn. Một báo cáo mới hoặc cấu hình mới cần được đánh giá theo chính sách, không tự thừa hưởng quyết định cũ.

**Nhánh biên độc lập:** nếu chỉ thay thời điểm đánh giá bằng 12:00 UTC cùng ngày, phiếu phải ghi “chờ phê duyệt mới” vì AP501 đã hết hạn. D_A không tự đổi; không tạo lại sản phẩm để giải quyết vấn đề thời hạn. Đây vẫn chỉ là sửa kết luận phân tích trên dữ kiện bài tập.

## 6. Chỉ chuyển tiếp cùng bản đã duyệt

### 6.1. Quy trình đúng giữ nguyên artifact

Sau khi `AP501` được lập, yêu cầu hợp lệ phải tiếp tục tham chiếu `D_A`. Chuyển tiếp sang môi trường khác là thao tác trên danh tính đã biết, không phải một cơ hội chọn lại gói bằng tên phiên bản, ngày tạo hoặc nhãn “mới nhất”. Nếu nơi lưu trữ thay đổi, hồ sơ vẫn phải chứng minh nhận được đúng đối tượng trong cùng phạm vi digest.

Không tạo lại sản phẩm chỉ vì đã bước sang môi trường tiếp theo. Hai lần đóng gói cùng commit vẫn có thể khác vì đầu vào, dấu thời gian hoặc công cụ. Nếu lần đóng gói mới cho `D_B`, nó là ứng viên khác: cần bằng chứng và phê duyệt gắn với `D_B`. Khả năng tái lập build là một mục tiêu riêng, không thay cho việc giữ nguyên artifact đã duyệt.

Nếu artifact đã duyệt hết thời hạn lưu trữ hoặc không còn truy xuất được, trạng thái là chưa thể chuyển tiếp. Không tự lấy một bản cùng tên hoặc tự tạo lại rồi giữ `AP501`. Cần xử lý hồ sơ ứng viên và đánh giá lại theo chính sách.

### 6.2. Cấu hình và dữ liệu cũng có phiên bản riêng

Cùng digest chỉ giải quyết danh tính sản phẩm, không bảo đảm mọi hành vi môi trường giống nhau. `CFG7`, `SC7`, nền tảng và các điều kiện tương thích phải được đối chiếu trước quyết định. Thay `CFG7` bằng `CFG8` có thể làm thay đổi ý nghĩa phê duyệt dù image không đổi.

Thông tin bí mật không được đưa vào báo cáo công khai, YAML ví dụ hoặc artifact. Hồ sơ chỉ lưu định danh cấu hình và kết quả kiểm tra quyền truy cập ở mức phù hợp, không lưu giá trị bí mật. Tách quyền đọc mã, tạo ứng viên, duyệt và chuyển tiếp giúp hạn chế việc một vai trò tự xác nhận toàn bộ chuỗi. Bài tập không cấp hoặc sử dụng quyền nào trong số này.

### 6.3. Quyết định và biên nhận là hai loại bằng chứng

Một bảng trạng thái hữu ích phân biệt rõ:

| Trạng thái | Điều đã biết | Điều chưa được phép khẳng định |
|---|---|---|
| Đang đánh giá | Một số kiểm tra chưa kết thúc | Chưa đủ điều kiện phát hành |
| Bị chặn | Có lỗi hoặc bằng chứng không hợp lệ | Không chuyển tiếp ứng viên |
| Chờ phê duyệt | Gate đạt nhưng chưa đủ quyết định hợp lệ | Chưa được phép chuyển tiếp |
| Đủ điều kiện | Gate, danh tính và phê duyệt cùng hợp lệ | Chưa chứng minh thay đổi đã diễn ra |
| Đã đối chiếu sau thay đổi | Có biên nhận đúng artifact, đích và kết quả quan sát | Không đồng nghĩa mọi rủi ro tương lai đã hết |

Biên nhận giả định cần lưu mã yêu cầu, phê duyệt, digest được chấp nhận, digest được quan sát theo cùng phạm vi, đích và cấu hình. Nếu không có biên nhận hoặc danh tính quan sát không khớp, không báo “đã phát hành thành công”. Khi có nhiều yêu cầu, hệ thống phải phân biệt yêu cầu hiện hành với yêu cầu cũ để một phê duyệt trước không vô tình đại diện cho ứng viên mới.

Quay về bản trước cũng phải chọn một artifact cụ thể, có bằng chứng phù hợp và tương thích trạng thái dữ liệu hiện tại. Không mặc định rằng phần mềm cũ luôn đọc được cơ sở dữ liệu đã thay đổi. Trong bài học, chỉ ghi nhận điều kiện quyết định này, không thực hiện rollback.

## Lỗi thường gặp và cách sửa

Bảng nêu biểu hiện sai, hệ quả và điều kiện sửa cho từng ca. “Cách sửa” là yêu cầu bằng chứng hoặc quyết định cần ghi trong hồ sơ đề xuất; không được tự đổi trường sang `success` để làm mất lỗi, và không thực thi công cụ trong bài học này.

Các ca sau **độc lập**. Mỗi ca bắt đầu từ hồ sơ VN-501 nguyên gốc rồi thay đúng dữ kiện nêu ở cột thứ hai. Không cộng dồn lỗi giữa các hàng.

| Ca | Thay đổi so với hồ sơ gốc | Quyết định phù hợp | Căn cứ | Cách sửa cụ thể |
|---|---|---|---|---|
| F1 | Gate mã có một phát hiện bắt buộc chưa xử lý | Chặn | Gate nguồn chưa đạt, dù mọi ca kiểm thử đạt | Ghi rõ phát hiện còn mở; chỉ xét lại khi có revision đã sửa và bộ bằng chứng liên quan được đánh giá lại, không bỏ gate mã. |
| F2 | Kiểm tra kiểu chỉ xét 30/36 module bắt buộc, không có giải trình | Chặn | Phạm vi thiếu, số lỗi bằng không không đủ | Yêu cầu báo cáo bao phủ 36/36 module bắt buộc gắn đúng revision; không dùng số lỗi 0 của phạm vi 30 module để thay thế. |
| F3 | Bộ integration bắt buộc có 24 ca `skipped` thay vì đạt | Chặn | Không có bằng chứng hành vi integration | Yêu cầu bằng chứng 24 ca integration thực sự đạt trên đầu vào đúng; không đổi tên skipped thành passed hoặc bỏ bộ bắt buộc. |
| F4 | Không có báo cáo kiểm thử dù trạng thái tổng hợp ghi `success` | Chặn | Thiếu bằng chứng gốc để đối chiếu | Yêu cầu báo cáo gốc có định danh, revision và các tổng kết quả đối chiếu được; giữ chặn cho tới khi đủ báo cáo hợp lệ. |
| F5 | Gate artifact hết thời gian, chưa có kết quả hợp lệ | Chặn ở lần đánh giá này | Không coi trạng thái kết thúc là thành công | Giữ kết luận thiếu bằng chứng; chỉ xét lại khi có báo cáo artifact hoàn tất, hợp lệ cho D_A và ảnh chụp bằng chứng tương ứng. |
| F6 | E502 đánh giá `D_B`, còn phê duyệt và yêu cầu chỉ `D_A` | Chặn | Artifact được kiểm tra khác artifact được duyệt | Yêu cầu bằng chứng artifact cho D_A; nếu chọn D_B thì lập ứng viên, ảnh chụp bằng chứng và phê duyệt riêng cho D_B. |
| F7 | Nhãn `1.4.0` hiện trỏ `D_B`, yêu cầu nhận `D_B`, AP501 vẫn duyệt `D_A` | Chặn | Nhãn không thay được ràng buộc digest | Đề xuất yêu cầu chỉ định D_A và đối chiếu đúng digest nhận; nếu chỉ có D_B thì giữ chặn, không dựa vào tag để nhận thay. |
| F8 | Provenance chưa được xác minh | Chặn | Có tài liệu nguồn gốc chưa đủ để tin tài liệu đó | Yêu cầu phán quyết xác minh nguồn gốc gắn đúng digest, revision và builder được chính sách tin cậy; có tệp attestation chưa đủ. |
| F9 | Yêu cầu được đánh giá lúc `12:00:00Z` cùng ngày | Chờ phê duyệt mới | Đã tới mốc hết hạn loại trừ của AP501 | Xin quyết định phê duyệt mới sau khi đối chiếu hiệu lực của bộ bằng chứng và bối cảnh; không kéo dài hạn AP501 bằng cách sửa hồ sơ cũ. |
| F10 | Yêu cầu dùng cấu hình `CFG8`, AP501 chỉ duyệt `CFG7` | Chặn, cần đánh giá lại | Giả định môi trường và phê duyệt không còn khớp | Yêu cầu đánh giá tương thích CFG8 và phê duyệt gắn đúng cấu hình đó; không coi AP501 cho CFG7 đã bao phủ thay đổi. |
| F11 | Gate kiểm thử vẫn đang chạy, chưa có báo cáo cuối | Chờ kết quả | Chưa được promotion nhưng chưa kết luận bộ kiểm thử thất bại | Ghi trạng thái chờ; chỉ đánh giá tiếp khi có báo cáo cuối đầy đủ và mọi gate bắt buộc hợp lệ, không coi đang chạy là đạt. |
| F12 | Tạo lại từ S1 ra `D_B` sau khi duyệt `D_A` | Chặn yêu cầu dùng D_B | Cùng nguồn không có nghĩa cùng sản phẩm | Chọn lại D_A nếu còn đủ điều kiện, hoặc coi D_B là ứng viên mới cần bằng chứng và phê duyệt riêng; không giữ AP501 cho bản khác. |

Điểm quan trọng là **không có promotion khi điều kiện chưa đầy đủ**. “Chờ” và “chặn” giúp mô tả nguyên nhân khác nhau, nhưng không trạng thái nào cấp phép chuyển tiếp.

Khi một ca kiểm thử chập chờn, hồ sơ cần giữ lịch sử lần lỗi và lần đánh giá lại, nguyên nhân, đầu vào và chính sách áp dụng. Chỉ lặp lại đến khi thấy một kết quả xanh rồi xóa dấu vết không tạo bằng chứng đáng tin. Nếu đầu vào hoặc bộ kiểm tra thay đổi, ảnh chụp `EV501` cũ không còn đại diện cho bộ bằng chứng mới.

## Bài thực hành

### Đề bài

Chỉ dùng dữ kiện trong bài. Viết quyết định và dẫn trường hồ sơ làm căn cứ, không tạo cấu hình CI hoặc thao tác trên dịch vụ thật. Sáu bài độc lập: mỗi bài bắt đầu từ VN-501 nguyên gốc rồi áp dụng đúng thay đổi đã nêu. Bài 1 đối chiếu cơ bản; bài 2–4 xử lý ngoại lệ; bài 5–6 phân tích bằng chứng và tổng hợp thiết kế hồ sơ.

1. Với hồ sơ gốc, lập bảng đối chiếu revision, digest, ảnh chụp bằng chứng, môi trường và thời hạn. Kết luận PR501 có đủ điều kiện không và có thể gọi là “đã triển khai” chưa.
2. Giữ nguyên mọi dữ kiện nhưng đổi `observed_received_digest_ref` thành `D_B`. Một người nhận xét “phiên bản vẫn là 1.4.0 nên được”. Giải thích sai ở đâu.
3. Giữ `D_A`, đổi thời điểm đánh giá thành `2030-06-01T12:00:00Z`. Còn thiếu điều kiện gì? Có cần mặc định tạo artifact khác không?
4. Một báo cáo nguồn ghi `110` unit đạt, `24` integration bỏ qua, `8` contract đạt và `142` ca thu thập. Có đủ bằng chứng theo `P1` không? Đối chiếu các tổng mà không gọi ca bỏ qua là ca đạt.
5. Gói cuối có cùng nguồn S1, nhưng báo cáo hành vi được lập từ checkout thay vì sản phẩm đóng gói. Hãy chỉ ra bằng chứng còn thiếu và loại lỗi nó có thể bỏ sót.
6. Đề xuất năm trường tối thiểu trong biên nhận để người khác phân biệt “được phép” với “đã thực hiện và đối chiếu”. Nêu một điều kiện bổ sung khi cân nhắc quay về bản trước.

### Đáp án gợi ý

<details>
<summary>Đối chiếu đáp án 6 bài thực hành sau khi tự giải</summary>


1. S1 khớp giữa nguồn và hồ sơ build; D_A khớp build, E502, AP501 và PR501; EV501 cùng xuất hiện ở phê duyệt và yêu cầu; đích, CFG7, SC7 đều khớp; 10:00 nằm trong hạn. PR501 đủ điều kiện theo dữ kiện giả lập, nhưng chưa có biên nhận để khẳng định đã triển khai.
2. D_B khác D_A, nên điều kiện nhận đúng sản phẩm không đạt. Nhãn phiên bản không khắc phục sai khác đó. Yêu cầu dùng D_B không được hưởng AP501.
3. AP501 hết hiệu lực tại mốc 12:00. Cần quyết định phê duyệt còn hiệu lực dựa trên bằng chứng vẫn hợp lệ. Hết hạn phê duyệt không tự làm D_A thay đổi và không tự đòi tạo sản phẩm khác; các gate vẫn phải được kiểm tra về hiệu lực theo chính sách.
4. Có `118` ca đạt và `24` ca bỏ qua, tổng `142`. Con số thu thập khớp nhưng gate integration bắt buộc chưa được chứng minh, nên P1 chặn ứng viên.
5. Thiếu báo cáo gắn hành vi với digest sản phẩm đóng gói. Có thể bỏ sót tài nguyên không được đưa vào gói, entry point sai hoặc import vô tình lấy mã trong checkout. Không đổi tên báo cáo nguồn thành báo cáo artifact để thay bằng chứng.
6. Tối thiểu có mã yêu cầu, mã phê duyệt hoặc EV501 liên quan, digest chấp nhận, digest quan sát và môi trường đích; cần thêm phiên bản cấu hình, thời điểm và kết quả quan sát để truy vết tốt hơn. Trước khi quay về bản cũ phải đánh giá tương thích trạng thái dữ liệu hiện tại, không chỉ so sánh số phiên bản.

</details>

## Câu hỏi tự kiểm tra

1. CI đạt có tự cấp phép phát hành không? Continuous delivery khác continuous deployment ở điểm nào?
2. Kiểm tra kiểu đạt có thay thế việc xác thực dữ liệu đầu vào lúc chạy không? Vì sao?
3. Digest khớp có tự chứng minh artifact đến từ nguồn đáng tin và không có lỗi không?
4. Vì sao cache không được dùng thay hồ sơ ứng viên phát hành?
5. Vì sao EV501 phải giữ nguyên bộ bằng chứng thay vì là một nhãn trỏ được sang báo cáo mới?
6. Một tên hiển thị có chữ “release-reviewer” đã đủ chứng minh người đó có thẩm quyền phê duyệt chưa?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không.** CI cung cấp bằng chứng kiểm tra, còn quyền phát hành phụ thuộc chính sách và phê duyệt. Continuous delivery chuẩn bị bản đủ điều kiện nhưng có thể chờ quyết định; continuous deployment tự chuyển tiếp khi toàn bộ điều kiện chính sách thỏa mãn.
2. **Không.** Kiểm tra kiểu xem xét hợp đồng tĩnh trong phạm vi công cụ phân tích được; dữ liệu thực tế vẫn có thể rỗng, vượt giới hạn hoặc không hợp lệ về nghiệp vụ. Vì vậy cần tách bằng chứng kiểu và bằng chứng hành vi/xác thực.
3. **Không.** Digest trong cùng phạm vi cho biết sự đồng nhất nội dung. Nguồn gốc cần được xác minh theo chính sách tin cậy; tính đúng của hành vi vẫn cần bằng chứng kiểm tra riêng.
4. **Cache chỉ tối ưu việc tái sử dụng dữ liệu.** Nó có thể chứa đầu vào hoặc kết quả cũ và không tự ràng buộc revision, digest, bằng chứng và phê duyệt của ứng viên hiện tại, nên không thay được hồ sơ phát hành.
5. **Để quyết định duyệt giữ đúng ý nghĩa.** Nếu EV501 đổi nội dung sau khi duyệt thì AP501 có thể bị hiểu là đã duyệt bằng chứng chưa từng được xem. Bộ bằng chứng thay đổi phải được nhận diện và đánh giá lại theo chính sách.
6. **Chưa đủ.** Cần bằng chứng vai trò được cấp, hiệu lực quyền, điều kiện khác người khởi tạo và trạng thái chưa thu hồi theo P1. Tên hiển thị không chứng minh các điều kiện đó.

</details>

## Checklist trước khi xuất bản

Checklist nghiệm thu **bài phân tích hồ sơ tĩnh**, không phải danh sách lệnh để triển khai:

- [ ] Đối chiếu đủ S1, L1, T1, W1 và P1 giữa nguồn, build và gate nguồn; ghi rõ mọi sai khác.
- [ ] Xác nhận gate mã đủ 42/42 tệp bắt buộc và không còn phát hiện bắt buộc chưa xử lý trong hồ sơ gốc.
- [ ] Xác nhận gate kiểu đủ 36/36 module và không có ngoại lệ chưa giải trình.
- [ ] Tính đúng 110 + 24 + 8 = 142 ca nguồn đạt; đối chiếu riêng failed, errors, skipped, xfailed và xpassed theo P1.
- [ ] Đối chiếu 6/6 ca artifact, nguồn import từ sản phẩm đóng gói, metadata, tài nguyên và phán quyết provenance; không lấy báo cáo checkout thay thế.
- [ ] Kiểm tra D_A khớp ở build, E502, digest nhận, AP501 và PR501 trong cùng phạm vi manifest OCI đơn nền tảng.
- [ ] Xác nhận EV501 giữ đúng B501, E501, E502, TC501 và P1; không trộn báo cáo mới vào ảnh chụp cũ.
- [ ] Đối chiếu quyền reviewer-B, điều kiện khác author-A và trạng thái chưa thu hồi; không chỉ dựa vào tên vai trò hiển thị.
- [ ] Kiểm tra thời điểm UTC nằm trong khoảng hiệu lực loại trừ mốc hết hạn; ca đúng 12:00 phải chờ phê duyệt mới.
- [ ] Đối chiếu production-fixture, linux/amd64, CFG7 và SC7 với TC501, AP501 và PR501; ghi chặn nếu bối cảnh không khớp.
- [ ] Phân biệt quyết định đủ điều kiện với biên nhận thực hiện; khi thiếu biên nhận, không ghi “đã triển khai”.
- [ ] Giữ các ca độc lập, đánh dấu mọi dữ liệu là giả lập và không đưa thông tin xác thực hay bước thực thi dịch vụ thật vào sản phẩm bài tập.

## Tổng kết

Một hồ sơ CI/CD tốt không chỉ cho biết “mọi job đều xanh”. Nó nối được **revision → đầu vào → kết quả kiểm tra → artifact theo digest → phê duyệt → yêu cầu và biên nhận**. Kiểm tra mã, kiểu và hành vi bổ sung cho nhau; kiểm tra artifact xác nhận sản phẩm đóng gói; phê duyệt chỉ có ý nghĩa khi gắn với đúng sản phẩm và đúng bối cảnh. Khi thiếu một mắt xích, kết luận đúng là chờ hoặc chặn, không suy đoán rằng bản gần giống cũng đủ điều kiện.


## Tài liệu tham khảo

1. [GitHub Docs — Workflow syntax for GitHub Actions](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#jobsjob_idneeds)  
   Tra cứu ý nghĩa quan hệ `needs`, điều kiện thành công và tác động của job thất bại hoặc bị bỏ qua.
2. [Astral — The Ruff Linter](https://docs.astral.sh/ruff/linter/)  
   Tra cứu phạm vi linter và cách lựa chọn tập quy tắc, làm căn cứ đọc gate kiểm tra mã.
3. [mypy — Common issues and solutions](https://mypy.readthedocs.io/en/stable/common_issues.html#no-errors-reported-for-obviously-wrong-code)  
   Tra cứu giới hạn khi hàm thiếu chú thích hoặc giá trị `Any` làm giảm phần mã được kiểm tra.
4. [pytest — Good Integration Practices](https://docs.pytest.org/en/stable/explanation/goodpractices.html)  
   Tra cứu sự khác nhau giữa kiểm tra gói đã cài và mã trong checkout, liên quan lỗi đóng gói ứng dụng.
5. [Docker Docs — Image digests](https://docs.docker.com/dhi/explore/security-concepts/digests/)  
   Tra cứu sự khác nhau giữa tag có thể đổi và digest gắn với nội dung để giữ đúng danh tính sản phẩm.
6. [GitHub Docs — Artifact attestations](https://docs.github.com/en/actions/concepts/security/artifact-attestations)  
   Tra cứu tuyên bố nguồn gốc và yêu cầu xác minh attestation; bằng chứng nguồn gốc không thay thế kiểm tra hành vi.
